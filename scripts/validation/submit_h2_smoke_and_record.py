"""Submit exactly one authorized H2-1 10-shot smoke job; do not wait/retry."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"


def main() -> None:
    auth_path = OUT / "authorization" / "h2_smoke_authorization.json"
    cost_path = OUT / "costing" / "h2_1_10_shot_cost.json"
    job_dir = OUT / "jobs" / "H2"
    submission_path = job_dir / "submission.json"
    if submission_path.exists():
        raise RuntimeError("H2 smoke submission already exists; refusing a duplicate job")
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    cost = json.loads(cost_path.read_text(encoding="utf-8"))
    if auth.get("physical_execution_allowed") is not True or auth.get("physical_jobs_submitted") != 0:
        raise RuntimeError("H2 execution gate is not open for exactly one job")
    if cost.get("shots") != 10 or cost.get("physical_target") != "H2-1":
        raise RuntimeError("H2 cost record does not authorize the requested job")
    import qnexus as qnx
    project = qnx.projects.get_or_create(name="budget-sqd-2fe2s-physical-phase4-h2")
    qnx.context.set_active_project(project)
    ref = qnx.circuits.get(id=cost["circuit_reference"])
    job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[10],
        n_qubits=[40],
        max_cost=[int(cost["recommended_max_cost_hqc"])],
        backend_config=qnx.QuantinuumConfig(device_name="H2-1"),
        project=project,
        name="BUDGET-SQD generation-2 H2-1 physical smoke",
        description="Single authorized 10-shot H2-1 smoke test; stop after submission.",
    )
    job_id = str(getattr(job, "id", job))
    submitted = datetime.now(timezone.utc).isoformat()
    job_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": 1,
        "stage": "H2_physical_smoke",
        "candidate_id": "generation_2_hybrid_angle_3",
        "target": "H2-1",
        "syntax_checker": "H2-1SC",
        "job_reference": job_id,
        "circuit_reference": cost["circuit_reference"],
        "circuit_sha256": cost["circuit_sha256"],
        "hugr_sha256_lineage": cost["hugr_sha256"],
        "requested_shots": 10,
        "n_qubits": 40,
        "max_cost_hqc": int(cost["recommended_max_cost_hqc"]),
        "provider_status_at_submission": str(getattr(job, "last_status", "SUBMITTED")),
        "submitted_utc": submitted,
        "physical_jobs_submitted": 1,
        "retry_submitted": False,
        "next_action": "wait_for_provider_completion; do not submit another job",
    }
    submission_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    auth.update({
        "physical_execution_allowed": False,
        "physical_jobs_submitted": 1,
        "h2_job_reference": job_id,
        "h2_provider_status_at_submission": record["provider_status_at_submission"],
        "h2_submitted_utc": submitted,
        "next_action": "wait_for_h2_completion; do_not_retry_or_submit_controls",
    })
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
