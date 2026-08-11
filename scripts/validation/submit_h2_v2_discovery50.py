"""Submit the one authorized H2-1 v2 50-shot extension; never batch or retry."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"
AUTH_PATH = V2 / "authorization" / "discovery_50_authorization.json"
COST_PATH = V2 / "costing" / "primary_50_followup_cost.json"
SUBMISSION_PATH = V2 / "discovery" / "primary_50" / "submission.json"
INTENT_PATH = V2 / "discovery" / "primary_50" / "submission_intent.json"
LEDGER_PATH = CAMPAIGN / "hqc_ledger.json"
CSV_PATH = CAMPAIGN / "hqc_ledger.csv"


def main() -> None:
    if SUBMISSION_PATH.exists():
        raise RuntimeError("50-shot discovery submission already exists; refusing a duplicate job")
    if INTENT_PATH.exists():
        raise RuntimeError("a prior 50-shot submission intent exists; recover or reconcile it before any retry")
    auth = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
    cost = json.loads(COST_PATH.read_text(encoding="utf-8"))
    if auth.get("status") != "AUTHORIZED_NOT_SUBMITTED" or auth.get("physical_execution_allowed") is not True or auth.get("submission_permitted") is not True:
        raise RuntimeError("50-shot authorization is not in the executable pre-submission state")
    if auth.get("shots") != 50 or auth.get("authorized_shots") != [50] or auth.get("maximum_jobs") != 1 or auth.get("device") != "H2-1":
        raise RuntimeError("authorization does not permit exactly one 50-shot H2-1 job")
    if cost.get("shot_count") != 50 or cost.get("device") != "H2-1SC" or cost.get("cost_only") is not True:
        raise RuntimeError("fresh 50-shot H2-1SC cost record does not match authorization")

    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    if len(ledger.get("rows", [])) != 3 or float(ledger.get("cumulative_actual_hqc", -1)) != 34.05:
        raise RuntimeError("pre-50-shot ledger is not the frozen three-row state")
    if any(row.get("experiment_id") == "h2_v2_discovery_50" for row in ledger["rows"]):
        raise RuntimeError("50-shot discovery ledger row already exists")

    SUBMISSION_PATH.parent.mkdir(parents=True, exist_ok=True)
    INTENT_PATH.write_text(json.dumps({
        "schema_version": 1,
        "status": "SUBMISSION_IN_FLIGHT",
        "authorization_stage": "H2_V2_DISCOVERY_50_ONLY",
        "device": "H2-1",
        "shots": 50,
        "circuit_reference": auth["circuit_reference"],
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "warning": "If the provider call returns a job but local write fails, do not retry; reconcile provider state first.",
    }, indent=2) + "\n", encoding="utf-8")

    import qnexus as qnx

    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-v2")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.get(id=auth["circuit_reference"])
    # This is deliberately the only physical start_execute_job call in this script.
    job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[50],
        n_qubits=[40],
        max_cost=[int(auth["maximum_cost_hqc"])],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1"),
        project=project,
        name="BUDGET-SQD v2 DISCOVERY_50 generation-2 H2-1",
        description="One authorized independent 50-shot H2-1 support-scaling job; stop after submission and analyze.",
    )
    job_id = str(getattr(job, "id", job))
    submitted = datetime.now(timezone.utc).isoformat()
    submission = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "authorization_stage": "H2_V2_DISCOVERY_50_ONLY",
        "status": "SUBMITTED",
        "candidate_id": auth["candidate_id"],
        "device": "H2-1",
        "cost_checker": "H2-1SC",
        "job_reference": job_id,
        "circuit_reference": auth["circuit_reference"],
        "uploaded_circuit_sha256": auth["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": auth["scientific_hugr_lineage"],
        "requested_shots": 50,
        "n_qubits": 40,
        "maximum_cost_hqc": auth["maximum_cost_hqc"],
        "provider_status_at_submission": str(getattr(job, "last_status", "SUBMITTED")),
        "submitted_utc": submitted,
        "physical_jobs_submitted": 1,
        "follow_up_jobs_submitted": 0,
        "retry_submitted": False,
        "independent_of_job_reference": "63679458-16c1-47e8-a823-4860efad8b4a",
        "next_action": "recover_this_job_only_and_apply_DISCOVERY_50_gate",
    }
    SUBMISSION_PATH.write_text(json.dumps(submission, indent=2) + "\n", encoding="utf-8")
    intent = json.loads(INTENT_PATH.read_text(encoding="utf-8"))
    intent.update({"status": "SUBMITTED", "job_reference": job_id, "submitted_utc": submitted})
    INTENT_PATH.write_text(json.dumps(intent, indent=2) + "\n", encoding="utf-8")
    row = {
        "stage": "discovery_50",
        "experiment_id": "h2_v2_discovery_50",
        "device": "H2-1",
        "shots": 50,
        "status": "submitted",
        "predicted_hqc": auth["predicted_hqc"],
        "actual_hqc": None,
        "cumulative_actual_hqc": float(ledger["cumulative_actual_hqc"]),
        "scientific_gate": "DISCOVERY_50",
        "gate_result": "submitted_pending_analysis",
        "job_id": job_id,
        "notes": "Exactly one independent 50-shot extension after positive G-B r5 utility; no 100-shot job was submitted.",
    }
    ledger["rows"].append(row)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    with CSV_PATH.open("a", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerow([row[field] if row[field] is not None else "" for field in (
            "stage", "experiment_id", "device", "shots", "status", "predicted_hqc", "actual_hqc",
            "cumulative_actual_hqc", "scientific_gate", "gate_result", "job_id", "notes"
        )])
    auth.update({
        "status": "SUBMITTED", "physical_execution_allowed": False, "submission_permitted": False,
        "job_reference": job_id, "provider_status_at_submission": submission["provider_status_at_submission"],
        "submitted_utc": submitted, "physical_jobs_submitted": 1, "follow_up_jobs_submitted": 0,
        "next_action": "recover_this_job_only_and_apply_DISCOVERY_50_gate",
    })
    AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    protocol_path = CAMPAIGN / "protocol_v2.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    protocol.update({"status": "DISCOVERY_50_SUBMITTED", "submission_permitted": False, "authorization_stage": "H2_V2_DISCOVERY_50_ONLY", "job_reference": job_id})
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path = CAMPAIGN / "v2_readiness.json"
    readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
    readiness.update({"status": "DISCOVERY_50_SUBMITTED_PENDING_ANALYSIS", "submission_permitted": False, "authorization_stage": "H2_V2_DISCOVERY_50_ONLY", "job_reference": job_id})
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(submission))


if __name__ == "__main__":
    main()
