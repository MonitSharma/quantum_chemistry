"""Submit exactly one authorized H2-1 HF control; requires explicit flags and never waits."""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--submit-physical", action="store_true")
    parser.add_argument("--acknowledge-hqc-spend", action="store_true")
    args = parser.parse_args()
    if not args.submit_physical or not args.acknowledge_hqc_spend:
        raise SystemExit("refusing physical submission: require --submit-physical --acknowledge-hqc-spend")
    auth_path = CAMPAIGN / "controls" / "hf" / "authorization.json"
    cost_path = CAMPAIGN / "controls" / "hf" / "costing.json"
    submission_path = CAMPAIGN / "controls" / "hf" / "submission.json"
    if submission_path.exists():
        raise RuntimeError("HF control already submitted; refusing duplicate")
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    cost = json.loads(cost_path.read_text(encoding="utf-8"))
    if auth.get("physical_execution_allowed") is not True or auth.get("authorized_shots") != [100]:
        raise RuntimeError("HF physical execution gate is not open")
    import qnexus as qnx
    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2-hf")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.get(id=cost["circuit_reference"])
    job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[100],
        n_qubits=[40],
        max_cost=[int(cost["recommended_max_cost_hqc"])],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1"),
        project=project,
        name="BUDGET-SQD H2-1 Hartree-Fock control",
        description="Single authorized 100-shot HF preparation and measurement control; stop after submission.",
    )
    job_id = str(getattr(job, "id", job))
    submitted = datetime.now(timezone.utc).isoformat()
    record = {
        "schema_version": 1,
        "experiment_id": "h2_hf_control_100",
        "stage": "HF_CONTROL",
        "hardware_stratum": "H2-1",
        "device": "H2-1",
        "job_reference": job_id,
        "circuit_reference": cost["circuit_reference"],
        "uploaded_circuit_sha256": cost["uploaded_circuit_sha256"],
        "primary_frozen_hugr_lineage_sha256": cost["primary_frozen_hugr_lineage_sha256"],
        "control_hugr_sha256": cost["control_hugr_sha256"],
        "requested_shots": 100,
        "n_qubits": 40,
        "max_cost_hqc": int(cost["recommended_max_cost_hqc"]),
        "predicted_hqc": cost["predicted_hqc"],
        "provider_status_at_submission": str(getattr(job, "last_status", "SUBMITTED")),
        "submitted_utc": submitted,
        "physical_jobs_submitted": 1,
        "retry_submitted": False,
        "next_action": "wait_for_hf_completion; do_not_retry_or_submit_discovery",
    }
    submission_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    auth.update({"state": "HF_CONTROL_SUBMITTED", "physical_execution_allowed": False, "physical_execution_submitted": True, "physical_jobs_submitted": 1, "job_reference": job_id, "provider_status_at_submission": record["provider_status_at_submission"], "submitted_utc": submitted, "next_action": "wait_for_hf_completion; do_not_retry_or_submit_discovery"})
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    ledger_path = CAMPAIGN / "hqc_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if any(row.get("experiment_id") == "h2_hf_control_100" for row in ledger.get("rows", [])):
        raise RuntimeError("HF ledger row already exists; refusing duplicate")
    ledger["rows"].append({"stage": "hf_control", "experiment_id": "h2_hf_control_100", "device": "H2-1", "shots": 100, "status": "submitted", "predicted_hqc": cost["predicted_hqc"], "actual_hqc": None, "cumulative_actual_hqc": ledger["cumulative_actual_hqc"], "scientific_gate": "HF_CONTROL_REQUIRED", "gate_result": "submitted_pending_analysis", "job_id": job_id, "notes": "One explicitly authorized HF control; no discovery job may be submitted before analysis."})
    ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
