"""Submit the one authorized H2-1 v2 discovery job; never batch or retry."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"
AUTH_PATH = V2 / "authorization" / "discovery_25_authorization.json"
SUBMISSION_PATH = V2 / "discovery" / "primary_25" / "submission.json"
LEDGER_PATH = CAMPAIGN / "hqc_ledger.json"
CSV_PATH = CAMPAIGN / "hqc_ledger.csv"


def main() -> None:
    if SUBMISSION_PATH.exists():
        raise RuntimeError("v2 discovery submission already exists; refusing a duplicate job")
    auth = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
    if auth.get("status") != "AUTHORIZED_NOT_SUBMITTED":
        raise RuntimeError("v2 authorization is not in the single-job pre-submission state")
    if auth.get("physical_execution_allowed") is not True or auth.get("submission_permitted") is not True:
        raise RuntimeError("v2 physical execution gate is not open")
    if auth.get("shots") != 25 or auth.get("authorized_shots") != [25] or auth.get("maximum_jobs") != 1:
        raise RuntimeError("authorization does not permit exactly one 25-shot job")
    if auth.get("device") != "H2-1" or auth.get("cost_checker") != "H2-1SC":
        raise RuntimeError("authorization target/cost-checker mismatch")

    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    old_ids = {row.get("job_id") for row in ledger.get("rows", [])}
    if len(old_ids) != 2 or float(ledger.get("cumulative_actual_hqc", -1)) != 21.58:
        raise RuntimeError("frozen pre-discovery ledger is not intact")

    import qnexus as qnx

    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-v2")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.get(id=auth["circuit_reference"])

    # This is deliberately the only start_execute_job call in this script.
    job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[25],
        n_qubits=[40],
        max_cost=[int(auth["maximum_cost_hqc"])],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1"),
        project=project,
        name="BUDGET-SQD v2 DISCOVERY_25 generation-2 H2-1",
        description="One authorized 25-shot H2-1 discovery job; stop after submission and analyze before any follow-up.",
    )
    job_id = str(getattr(job, "id", job))
    submitted = datetime.now(timezone.utc).isoformat()

    discovery_dir = SUBMISSION_PATH.parent
    discovery_dir.mkdir(parents=True, exist_ok=True)
    submission = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "authorization_stage": "H2_V2_DISCOVERY_25_ONLY",
        "status": "SUBMITTED",
        "candidate_id": auth["candidate_id"],
        "device": "H2-1",
        "cost_checker": "H2-1SC",
        "job_reference": job_id,
        "circuit_reference": auth["circuit_reference"],
        "uploaded_circuit_sha256": auth["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": auth["scientific_hugr_lineage"],
        "requested_shots": 25,
        "n_qubits": 40,
        "maximum_cost_hqc": auth["maximum_cost_hqc"],
        "provider_status_at_submission": str(getattr(job, "last_status", "SUBMITTED")),
        "submitted_utc": submitted,
        "physical_jobs_submitted": 1,
        "retry_submitted": False,
        "follow_up_jobs_submitted": 0,
        "next_action": "recover_this_job_only_and_apply_DISCOVERY_25_gate",
    }
    SUBMISSION_PATH.write_text(json.dumps(submission, indent=2) + "\n", encoding="utf-8")

    row = {
        "stage": "discovery_25",
        "experiment_id": "h2_v2_discovery_25",
        "device": "H2-1",
        "shots": 25,
        "status": "submitted",
        "predicted_hqc": auth["predicted_hqc"],
        "actual_hqc": None,
        "cumulative_actual_hqc": float(ledger["cumulative_actual_hqc"]),
        "scientific_gate": "DISCOVERY_25",
        "gate_result": "submitted_pending_analysis",
        "job_id": job_id,
        "notes": "Exactly one authorized v2 discovery job; no 50/100-shot job was submitted.",
    }
    ledger["rows"].append(row)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    with CSV_PATH.open("a", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerow([row[field] if row[field] is not None else "" for field in (
            "stage", "experiment_id", "device", "shots", "status", "predicted_hqc", "actual_hqc",
            "cumulative_actual_hqc", "scientific_gate", "gate_result", "job_id", "notes"
        )])

    auth.update({
        "status": "SUBMITTED",
        "physical_execution_allowed": False,
        "submission_permitted": False,
        "job_reference": job_id,
        "provider_status_at_submission": submission["provider_status_at_submission"],
        "submitted_utc": submitted,
        "physical_jobs_submitted": 1,
        "follow_up_jobs_submitted": 0,
        "next_action": "recover_this_job_only_and_apply_DISCOVERY_25_gate",
    })
    AUTH_PATH.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    protocol_path = CAMPAIGN / "protocol_v2.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    protocol.update({"status": "DISCOVERY_25_SUBMITTED", "submission_permitted": False, "authorization_ready": False, "authorization_stage": "H2_V2_DISCOVERY_25_ONLY", "job_reference": job_id})
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path = CAMPAIGN / "v2_readiness.json"
    readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
    readiness.update({"status": "DISCOVERY_25_SUBMITTED_PENDING_ANALYSIS", "submission_permitted": False, "authorization_stage": "H2_V2_DISCOVERY_25_ONLY", "job_reference": job_id})
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(submission))


if __name__ == "__main__":
    main()
