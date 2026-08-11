"""Authorize exactly one justified H2-1 v2 50-shot discovery extension; never submit."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
V2 = CAMPAIGN / "v2"
AUTH25 = V2 / "authorization" / "discovery_25_authorization.json"
AUTH50 = V2 / "authorization" / "discovery_50_authorization.json"
COST50 = V2 / "costing" / "primary_50_followup_cost.json"
ANALYSIS25 = V2 / "discovery" / "primary_25" / "analysis.json"
LEDGER = CAMPAIGN / "hqc_ledger.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    if AUTH50.exists():
        raise RuntimeError("50-shot authorization already exists; refusing a duplicate authorization")
    auth25 = load(AUTH25)
    cost = load(COST50)
    analysis = load(ANALYSIS25)
    ledger = load(LEDGER)
    if auth25.get("status") != "COMPLETED" or auth25.get("physical_jobs_submitted") != 1:
        raise RuntimeError("the authorized 25-shot discovery job is not completed")
    if analysis.get("gate") != "G_B_SUPPORT_R5_ONLY_EVALUATE_UTILITY" or analysis.get("gate_result") != "r5_utility_positive":
        raise RuntimeError("the G-B positive r5 utility gate does not justify a 50-shot extension")
    if cost.get("cost_only") is not True or cost.get("cost_checker") != "H2-1SC" or cost.get("device") != "H2-1SC" or cost.get("shot_count") != 50:
        raise RuntimeError("fresh 50-shot H2-1SC cost record is invalid")
    predicted = float(cost["predicted_hqc"])
    actual_before = float(ledger["cumulative_actual_hqc"])
    incremental_before = actual_before - 21.58
    if incremental_before < 0 or incremental_before + predicted > 50:
        raise RuntimeError("fresh 50-shot estimate exceeds the 50-HQC discovery-stage ceiling")
    if any(row.get("experiment_id") == "h2_v2_discovery_50" for row in ledger.get("rows", [])):
        raise RuntimeError("a 50-shot discovery ledger row already exists")
    max_cost = math.ceil(predicted * 1.1)
    record = {
        "schema_version": 1,
        "protocol_version": "h2-physical-transfer-v2",
        "authorization_stage": "H2_V2_DISCOVERY_50_ONLY",
        "status": "AUTHORIZED_NOT_SUBMITTED",
        "candidate_id": "generation_2_hybrid_angle_3",
        "device": "H2-1",
        "cost_checker": "H2-1SC",
        "circuit_reference": cost["circuit_ref"],
        "uploaded_circuit_sha256": cost["uploaded_circuit_sha256"],
        "scientific_hugr_lineage": cost["scientific_hugr_lineage"],
        "shots": 50,
        "authorized_shots": [50],
        "maximum_jobs": 1,
        "predicted_hqc": predicted,
        "maximum_cost_hqc": max_cost,
        "discovery_stage_hard_ceiling_hqc": 50,
        "cumulative_actual_hqc_before_submission": actual_before,
        "incremental_actual_hqc_before_submission": incremental_before,
        "predicted_incremental_actual_hqc_after_submission": incremental_before + predicted,
        "physical_execution_allowed": True,
        "submission_permitted": True,
        "fresh_cost_required_satisfied_by": "v2/costing/primary_50_followup_cost.json",
        "physical_jobs_submitted_before_authorization": len(ledger.get("rows", [])),
        "no_25_or_100_shot_authorization": True,
        "support_gate_basis": {
            "discovery_25_job_reference": analysis["job_reference"],
            "unique_anchor_novel_r5": analysis["unique_anchor_novel_r5"],
            "unique_anchor_novel_r10": analysis["unique_anchor_novel_r10"],
            "GQ_K100_r5": analysis["fixed_budget_metrics"]["r5"]["GQ_K100_r5"],
            "deltaGbest_Eh": analysis["fixed_budget_metrics"]["r5"]["deltaGbest_Eh"],
        },
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "next_action": "submit exactly one independent 50-shot H2-1 job, then stop and analyze immediately",
    }
    AUTH50.parent.mkdir(parents=True, exist_ok=True)
    AUTH50.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    protocol_path = CAMPAIGN / "protocol_v2.json"
    protocol = load(protocol_path)
    protocol.update({"status": "AUTHORIZED_DISCOVERY_50", "next_proposed_stage": "DISCOVERY_50", "submission_permitted": True, "authorization_stage": "H2_V2_DISCOVERY_50_ONLY", "authorization_reference": "v2/authorization/discovery_50_authorization.json"})
    protocol_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    readiness_path = CAMPAIGN / "v2_readiness.json"
    readiness = load(readiness_path)
    readiness.update({"status": "AUTHORIZED_DISCOVERY_50_NOT_SUBMITTED", "next_proposed_stage": "DISCOVERY_50", "submission_permitted": True, "authorization_stage": "H2_V2_DISCOVERY_50_ONLY", "authorization_reference": "v2/authorization/discovery_50_authorization.json"})
    readiness_path.write_text(json.dumps(readiness, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
