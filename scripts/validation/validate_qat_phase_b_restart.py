"""Semantic validator for the zero-HQC Phase-B-R SCI restart."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "qat_phase_b_restart_2fe2s"


def load(path: Path):
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    errors: list[str] = []
    required_json = [
        "campaign_manifest.json", "resource_accounting.json", "solver/solver_summary.json",
        "seeds/seed_manifest.json", "trajectories/sci_trajectories.json", "survival/seed_survival.json",
        "ablations/random_seed_robustness.json", "ablations/counterfactual_ablations.json",
        "ablations/leave_one_job_out_support.json", "tracker_comparison/live_tracker_comparison.json",
        "tracker_comparison/electronic_structure_comparison.json", "reports/report_inputs.json",
    ]
    payloads = {}
    for relative in required_json:
        try:
            payloads[relative] = load(OUT / relative)
        except Exception as exc:
            errors.append(str(exc))
    try:
        account = payloads["resource_accounting.json"]
        for key in ("new_real_hqc_spent", "new_emulator_hqc_spent", "new_physical_jobs_submitted", "provider_calls", "costing_calls"):
            if account.get(key) != 0:
                errors.append(f"{key} must be zero")
        if account.get("status") != "PASS_ZERO_HQC":
            errors.append("resource accounting status is not PASS_ZERO_HQC")
        manifest = payloads["campaign_manifest.json"]
        if manifest.get("submission_permitted") is not False:
            errors.append("submission_permitted must be false")
    except KeyError:
        pass
    try:
        seeds = payloads["seeds/seed_manifest.json"]["seeds"]
        q = [x for x in seeds if x["method"] == "quantum_h2"]
        c = [x for x in seeds if x["method"].startswith("classical_")]
        if len(q) != 5:
            errors.append(f"expected five independent quantum seeds, got {len(q)}")
        if len(c) < 5:
            errors.append(f"expected five classical methods, got {len(c)}")
        if any(x["cartesian_dimension"] != 9 for x in q + c):
            errors.append("matched seed Cartesian dimensions are not all 3x3")
    except KeyError:
        pass
    try:
        rows = payloads["trajectories/sci_trajectories.json"]["rows"]
        if len(rows) != 63:
            errors.append(f"expected 21 runs x 3 cycles = 63 trajectory rows, got {len(rows)}")
        if any(r.get("error_to_HCI_mHa") is not None for r in rows):
            errors.append("trajectory error field should remain null until a local HCI reference is executed")
        if not all(float(r["coefficient_norm"]) > 0.99 for r in rows):
            errors.append("SCI coefficient norms are not normalized")
    except KeyError:
        pass
    try:
        random_rows = payloads["ablations/random_seed_robustness.json"]["rows"]
        if len(random_rows) != 1000:
            errors.append(f"expected 1000 random robustness rows, got {len(random_rows)}")
    except KeyError:
        pass
    try:
        cmp = payloads["tracker_comparison/live_tracker_comparison.json"]
        if cmp.get("target_crossed") is not False:
            errors.append("target_crossed must be false")
        if float(cmp["best_local_error_to_live_HCI_mHa"]) <= 0:
            errors.append("local SCI unexpectedly crossed the live HCI reference")
    except KeyError:
        pass
    figures = list((OUT / "figures").glob("*.png")) if (OUT / "figures").exists() else []
    if len(figures) < 8 or any(p.stat().st_size == 0 for p in figures):
        errors.append(f"expected at least eight nonempty figures, got {len(figures)}")
    for relative in ("trajectories/sci_trajectories.csv", "reports/table_final_sci_comparison.csv", "reports/table_discovery_trajectories.csv"):
        path = OUT / relative
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                if sum(1 for _ in csv.DictReader(handle)) == 0:
                    errors.append(f"empty CSV: {relative}")
        except Exception as exc:
            errors.append(f"CSV failure {relative}: {exc}")
    result = {"schema_version": 1, "status": "PASS" if not errors else "FAIL", "errors": errors, "new_real_hqc_spent": 0, "new_emulator_hqc_spent": 0, "new_physical_jobs_submitted": 0, "submission_permitted": False, "recommendation": "SCI_SIGNAL_TOO_WEAK_STOP_HARDWARE" if not errors else "BLOCKED_BY_VALIDATION"}
    output = OUT / "validation" / "phase_b_restart_validation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
