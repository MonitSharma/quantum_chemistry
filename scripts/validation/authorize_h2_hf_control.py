"""Authorize one H2-1 100-shot HF control after the fresh cost gate; no submission."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"


def main() -> None:
    state = json.loads((CAMPAIGN / "campaign_state.json").read_text(encoding="utf-8"))
    cost = json.loads((CAMPAIGN / "controls" / "hf" / "costing.json").read_text(encoding="utf-8"))
    auth_path = CAMPAIGN / "controls" / "hf" / "authorization.json"
    auth = json.loads(auth_path.read_text(encoding="utf-8"))
    protocol = json.loads((CAMPAIGN / "protocol.json").read_text(encoding="utf-8"))
    ledger = json.loads((CAMPAIGN / "hqc_ledger.json").read_text(encoding="utf-8"))
    guard = protocol["cost_guards_hqc"]
    cumulative = float(ledger["cumulative_actual_hqc"])
    max_cost = int(cost["recommended_max_cost_hqc"])
    checks = {
        "state_is_hf_required": state.get("state") == "HF_CONTROL_REQUIRED",
        "fresh_cost": cost.get("status") == "fresh_cost_only" and float(cost.get("predicted_hqc", 0)) > 0,
        "single_job_cap": max_cost <= int(guard["max_single_physical_job"]),
        "stage_cap": cumulative + max_cost <= int(guard["max_stage"]),
        "campaign_cap": cumulative + max_cost <= int(guard["max_new_campaign"]),
        "target": cost.get("device") == "H2-1" and cost.get("syntax_checker") == "H2-1SC",
        "shots": cost.get("shots") == 100,
        "no_prior_hf_submission": not (CAMPAIGN / "controls" / "hf" / "submission.json").exists(),
        "not_already_authorized": auth.get("physical_execution_allowed") is False,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"HF authorization gate failed: {failed}")
    auth.update({
        "state": "AUTHORIZED_ONE_HF_CONTROL",
        "physical_execution_allowed": True,
        "physical_execution_submitted": False,
        "authorized_shots": [100],
        "maximum_jobs": 1,
        "maximum_cost_hqc": max_cost,
        "authorization_decision": "AUTHORIZE_EXACTLY_ONE_H2_HF_CONTROL",
        "gate_checks": checks,
        "next_action": "submit only with --submit-physical --acknowledge-hqc-spend; then stop",
    })
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    validation = {"schema_version": 1, "status": "PASS_HF_COST_GATE_AUTHORIZED_PENDING_SUBMISSION", "checks": checks, "predicted_hqc": cost["predicted_hqc"], "recommended_max_cost_hqc": max_cost, "cumulative_actual_hqc": cumulative, "physical_execution_submitted": False}
    (CAMPAIGN / "controls" / "hf" / "preflight_validation.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(validation))


if __name__ == "__main__":
    main()
