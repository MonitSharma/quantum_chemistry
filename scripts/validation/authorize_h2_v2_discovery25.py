"""Authorize exactly one H2-1 v2 25-shot discovery job; never submits."""
from __future__ import annotations

import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    protocol_path = CAMPAIGN / "protocol_v2.json"
    readiness_path = CAMPAIGN / "v2_readiness.json"
    cost_path = V2 / "costing" / "primary_25.json"
    summary_path = V2 / "costing" / "V2_COST_SUMMARY.json"
    protocol = load(protocol_path)
    readiness = load(readiness_path)
    cost = load(cost_path)
    summary = load(summary_path)
    ledger = load(CAMPAIGN / "hqc_ledger.json")
    if protocol.get("submission_permitted") is not False or readiness.get("submission_permitted") is not False:
        raise RuntimeError("v2 is already authorized or has an unexpected state")
    if protocol.get("next_proposed_stage") != "DISCOVERY_25" or readiness.get("next_proposed_stage") != "DISCOVERY_25":
        raise RuntimeError("v2 next stage is not DISCOVERY_25")
    if cost.get("device") != "H2-1SC" or cost.get("shot_count") != 25 or cost.get("cost_checker") != "H2-1SC":
        raise RuntimeError("primary 25 cost record is not an H2-1SC 25-shot estimate")
    if float(cost["predicted_hqc"]) > 20 or not summary.get("primary_25_cost_gate_pass"):
        raise RuntimeError("primary 25-shot cost gate failed")
    if len(ledger.get("rows", [])) != 2 or float(ledger.get("cumulative_actual_hqc", 0)) != 21.58:
        raise RuntimeError("unexpected prior physical ledger; refusing authorization")
    max_cost = int(math.ceil(float(cost["predicted_hqc"]) * 1.10))
    if max_cost > 20:
        raise RuntimeError("conservative 25-shot max cost exceeds the 20-HQC gate")
    auth = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "authorization_stage": "H2_V2_DISCOVERY_25_ONLY",
        "status": "AUTHORIZED_NOT_SUBMITTED",
        "candidate_id": "generation_2_hybrid_angle_3",
        "device": "H2-1",
        "cost_checker": "H2-1SC",
        "circuit_reference": cost["circuit_ref"],
        "uploaded_circuit_sha256": cost["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": cost["scientific_hugr_lineage"],
        "shots": 25,
        "authorized_shots": [25],
        "maximum_jobs": 1,
        "predicted_hqc": cost["predicted_hqc"],
        "maximum_cost_hqc": max_cost,
        "discovery_stage_hard_ceiling_hqc": 50,
        "cumulative_actual_hqc_before_submission": 21.58,
        "physical_execution_allowed": True,
        "submission_permitted": True,
        "fresh_cost_required_satisfied_by": "v2/costing/primary_25.json",
        "physical_jobs_submitted_before_authorization": 2,
        "no_50_or_100_shot_authorization": True,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "next_action": "submit exactly one 25-shot H2-1 job, then stop and analyze immediately",
    }
    auth_path = V2 / "authorization" / "discovery_25_authorization.json"
    auth_path.parent.mkdir(parents=True, exist_ok=True)
    auth_path.write_text(json.dumps(auth, indent=2) + "\n", encoding="utf-8")
    protocol.update({"status": "AUTHORIZED_DISCOVERY_25", "submission_permitted": True, "authorization_stage": "H2_V2_DISCOVERY_25_ONLY", "fresh_cost_required": True, "authorization_reference": str(auth_path.relative_to(CAMPAIGN))})
    readiness.update({"status": "AUTHORIZED_DISCOVERY_25_NOT_SUBMITTED", "submission_permitted": True, "authorization_stage": "H2_V2_DISCOVERY_25_ONLY", "authorization_reference": str(auth_path.relative_to(CAMPAIGN))})
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(auth))


if __name__ == "__main__":
    main()
