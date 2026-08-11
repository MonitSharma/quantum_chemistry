"""Idempotent, non-submitting state machine for the H2-1 physical campaign."""
from __future__ import annotations
import json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
PHASE4 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
STATE_PATH = CAMPAIGN / "campaign_state.json"


def load(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if trials <= 0:
        return (0.0, 1.0)
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * trials)) / trials) / denominator
    return (max(0.0, centre - radius), min(1.0, centre + radius))


def hf_gate_decision(analysis: dict) -> str:
    n = int(analysis.get("returned_shots", 0))
    sector = int(analysis.get("particle_valid_shots", 0))
    hf = int(analysis.get("hf_exact_recovery_count", 0))
    sector_point = sector / n if n else 0.0
    hf_point = hf / n if n else 0.0
    sector_low, sector_high = wilson_interval(sector, n)
    hf_low, hf_high = wilson_interval(hf, n)
    if sector_point >= 0.90 and hf_point >= 0.90 and sector_low >= 0.85 and hf_low >= 0.85:
        return "HF_CONTROL_PASS"
    if sector_high <= 0.80 or hf_high <= 0.80:
        return "HF_CONTROL_INVESTIGATE"
    return "HF_CONTROL_INVESTIGATE"


def main(write: bool = True) -> dict:
    protocol = load(CAMPAIGN / "protocol.json", {})
    ledger = load(CAMPAIGN / "hqc_ledger.json", {"rows": [], "cumulative_actual_hqc": 0.0})
    smoke = load(CAMPAIGN / "smoke" / "analysis" / "h2_smoke_summary.json")
    if smoke is None:
        smoke = load(PHASE4 / "statistics" / "h2_smoke_result.json")
    hf = load(CAMPAIGN / "controls" / "hf" / "analysis.json")
    hf_submission = load(CAMPAIGN / "controls" / "hf" / "submission.json")
    discovery25 = load(CAMPAIGN / "discovery" / "primary_25" / "analysis.json")
    discovery50 = load(CAMPAIGN / "discovery" / "primary_50" / "analysis.json")
    primary = [load(CAMPAIGN / "primary" / f"rep0{i}" / "analysis.json") for i in range(1, 6)]
    primary = [row for row in primary if row]
    rows = ledger.get("rows", [])
    cumulative = float(ledger.get("cumulative_actual_hqc", sum(float(row.get("actual_hqc", 0) or 0) for row in rows)))
    submitted_ids = [row.get("job_id") for row in rows if row.get("job_id")]
    duplicate_ids = sorted({job_id for job_id in submitted_ids if submitted_ids.count(job_id) > 1})
    if not smoke:
        state, next_action = "SMOKE_REQUIRED", "recover the existing H2 smoke evidence before any new spending"
    elif hf_submission and not hf:
        state, next_action = "HF_CONTROL_RUNNING", "wait for the submitted HF control; do not retry or submit discovery"
    elif not hf:
        state, next_action = "HF_CONTROL_REQUIRED", "prepare and fresh-cost the 100-shot H2-1 Hartree-Fock control; do not submit yet"
    elif hf_gate_decision(hf) != "HF_CONTROL_PASS":
        state, next_action = "HF_CONTROL_INVESTIGATE", "stop spending and investigate HF validity, mapping, compilation, and measurement metadata"
    elif not discovery25:
        state, next_action = "DISCOVERY_25_REQUIRED", "fresh-cost the frozen 25-shot primary candidate; submit only after explicit gate"
    elif int(discovery25.get("anchor_novel", 0)) >= int(protocol.get("stopping_policy", {}).get("discovery_anchor_novel_minimum_for_r5", 5)):
        state, next_action = "PRIMARY_3_REQUIRED", "fresh-cost and consider three independent 100-shot primary jobs"
    elif not discovery50:
        state, next_action = "DISCOVERY_50_REQUIRED", "fresh-cost at most one 50-shot discovery job; do not submit 100 shots"
    elif int(discovery50.get("anchor_novel", 0)) < int(protocol.get("stopping_policy", {}).get("discovery_anchor_novel_minimum_for_r5", 5)):
        state, next_action = "DISCOVERY_FAILED", "stop as PHYSICAL_SUPPORT_LIMITED_ON_H2_1"
    elif len(primary) < 3:
        state, next_action = "PRIMARY_3_REQUIRED", "complete only the remaining independent primary jobs after fresh cost gates"
    else:
        state, next_action = "PRIMARY_SIGNAL_PENDING", "analyze three independent primary jobs before any control or replication"
    payload = {
        "schema_version": 1,
        "controller": "h2_campaign_controller",
        "hardware_stratum": "H2-1",
        "state": state,
        "next_action": next_action,
        "submission_permitted": False,
        "cumulative_actual_hqc": cumulative,
        "remaining_new_campaign_hqc": float(protocol.get("cost_guards_hqc", {}).get("max_new_campaign", 250)) - cumulative,
        "ledger_rows": len(rows),
        "physical_job_ids": submitted_ids,
        "duplicate_job_ids": duplicate_ids,
        "smoke_completed": bool(smoke),
        "hf_control_present": bool(hf),
        "hf_control_submitted": bool(hf_submission),
        "hf_gate": hf_gate_decision(hf) if hf else None,
        "primary_25_present": bool(discovery25),
        "primary_50_present": bool(discovery50),
        "primary_completed": len(primary),
        "pooling_forbidden": True,
        "provider_failures_are_not_negative_chemistry": True,
    }
    if duplicate_ids:
        payload["state"] = "STOP_DUPLICATE_SUBMISSION"
        payload["next_action"] = "stop and reconcile duplicate job IDs before any further action"
    if payload["remaining_new_campaign_hqc"] < 0:
        payload["state"] = "STOP_HQC_CAP"
        payload["next_action"] = "stop; campaign cap exceeded"
    if write:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload))
    return payload


if __name__ == "__main__":
    main()
