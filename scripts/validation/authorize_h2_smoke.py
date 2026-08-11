"""Promote the fresh H2 cost record to exactly one authorized smoke job."""
from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
EXPECTED_HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"


def main() -> None:
    auth_path = OUT / "authorization" / "h2_smoke_authorization.json"
    cost_path = OUT / "costing" / "h2_1_10_shot_cost.json"
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    cost = json.loads(cost_path.read_text(encoding="utf-8"))
    checks = {
        "target": auth.get("physical_target") == "H2-1" and cost.get("physical_target") == "H2-1",
        "stage": auth.get("authorization_stage") == "H2_SMOKE_ONLY",
        "shots": auth.get("authorized_shots") == [10] and cost.get("shots") == 10,
        "single_job": auth.get("maximum_jobs") == 1 and auth.get("physical_jobs_submitted") == 0,
        "fresh_cost": cost.get("status") == "fresh" and float(cost.get("predicted_hqc", 0)) > 0,
        "cost_ceiling": int(cost.get("recommended_max_cost_hqc", 0)) <= 45,
        "frozen_hugr_lineage": cost.get("hugr_sha256") == EXPECTED_HUGR,
        "h2_circuit_reference": bool(cost.get("circuit_reference")) and bool(cost.get("circuit_sha256")),
        "not_already_authorized": auth.get("physical_execution_allowed") is False,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"H2 authorization gate failed: {failed}")
    auth.update({
        "physical_execution_allowed": True,
        "physical_jobs_submitted": 0,
        "authorization_decision": "AUTHORIZE_EXACTLY_ONE_H2_SMOKE_JOB",
        "authorization_basis": "fresh H2-1SC 10-shot cost; H2 CircuitRef format; frozen candidate lineage",
        "h2_authorization_pending_commit": False,
        "authorization_commit": "pending_commit_creation",
    })
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    validation = {
        "schema_version": 1,
        "status": "PASS_H2_SMOKE_AUTHORIZED_PENDING_COMMIT",
        "checks": checks,
        "physical_target": "H2-1",
        "authorized_shots": [10],
        "maximum_jobs": 1,
        "physical_jobs_submitted": 0,
        "fresh_h2_10_shot_cost": cost["predicted_hqc"],
        "fresh_h2_10_shot_confidence_percent": cost["confidence_percent"],
        "hugr_sha256": cost["hugr_sha256"],
        "circuit_sha256": cost["circuit_sha256"],
    }
    (OUT / "h2_smoke_preflight_validation.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(validation))


if __name__ == "__main__":
    main()
