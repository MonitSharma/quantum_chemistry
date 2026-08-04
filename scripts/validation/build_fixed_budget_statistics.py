"""Build independent-job statistics and corrected scientific gates."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"
KS = (100, 250, 500, 1000)
RS = (1, 2, 5, 10)
FAMILIES = ("common_asci_anchor", "common_hf_coupling_anchor", "same_method_anchor")


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def bootstrap(values, seed=20260804, n=10000):
    values = np.asarray(values, dtype=float)
    if len(values) < 2:
        mean = float(values.mean()) if len(values) else None
        return {"low": mean, "high": mean, "n_bootstrap": 0}
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(n, len(values)), replace=True).mean(axis=1)
    return {"low": float(np.quantile(draws, 0.025)), "high": float(np.quantile(draws, 0.975)), "n_bootstrap": n}


def summary(rows):
    q = [row for row in rows if row.get("primary_valid") is True]
    values_q = [float(row["quantum_gain_Eh"]) for row in q]
    excess = [float(row["excess_gain_Eh"]) for row in q]
    best = [float(row["strongest_classical_gain_Eh"]) for row in q]
    positives = sum(value > 1e-10 for value in values_q)
    beat = sum(value > 0 for value in excess)
    base = {"independent_job_count": len({row["independent_job_label"] for row in rows}),
            "successful_support_job_count": len({row["independent_job_label"] for row in q}),
            "support_shortfall_job_count": len({row["independent_job_label"] for row in rows if row.get("support_status") == "support_shortfall"}),
            "mean_quantum_gain_Eh": float(np.mean(values_q)) if values_q else None,
            "median_quantum_gain_Eh": float(np.median(values_q)) if values_q else None,
            "std_quantum_gain_Eh": float(np.std(values_q, ddof=1)) if len(values_q) > 1 else None,
            "minimum_quantum_gain_Eh": float(np.min(values_q)) if values_q else None,
            "maximum_quantum_gain_Eh": float(np.max(values_q)) if values_q else None,
            "positive_gain_fraction": positives / len(values_q) if values_q else None,
            "mean_strongest_classical_gain_Eh": float(np.mean(best)) if best else None,
            "mean_excess_gain_Eh": float(np.mean(excess)) if excess else None,
            "median_excess_gain_Eh": float(np.median(excess)) if excess else None,
            "std_excess_gain_Eh": float(np.std(excess, ddof=1)) if len(excess) > 1 else None,
            "fraction_beating_strongest_classical": beat / len(excess) if excess else None,
            "quantum_gain_bootstrap_95": bootstrap(values_q),
            "excess_gain_bootstrap_95": bootstrap(excess, seed=20260805),
            "numerical_tolerance_Eh": 1e-10}
    return base


def main():
    payload = load("fixed_budget_quantum_reanalysis.json")
    rows = payload["rows"]
    groups = defaultdict(list)
    for row in rows:
        groups[(row["candidate_id"], row["phase"], row["anchor_family"], int(row["K"]), int(row["r"]))].append(row)
    out = []
    for key, group in sorted(groups.items()):
        candidate, phase, family, K, r = key
        record = {"candidate_id": candidate, "phase": phase, "anchor_family": family, "K": K, "r": r}
        record.update(summary(group)); out.append(record)
    (OUT / "independent_job_fixed_budget_statistics.json").write_text(json.dumps({"schema_version": 1, "replication_unit": "independent_Nexus_job", "rows": out}, indent=2) + "\n", encoding="utf-8")
    fields = sorted({key for row in out for key in row if not isinstance(row[key], dict)})
    with (OUT / "independent_job_fixed_budget_statistics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore"); writer.writeheader(); writer.writerows(out)

    # The summary is intentionally restricted to the principal common ASCI
    # anchor and the largest fixed-budget replacement requested by the spec.
    principal = [row for row in out if row["anchor_family"] == "common_asci_anchor" and row["K"] == 100 and row["r"] == 10]
    by_candidate = defaultdict(list)
    for row in principal: by_candidate[row["candidate_id"]].append(row)
    candidate_rows = []
    for candidate, group in sorted(by_candidate.items()):
        phase2 = next((row for row in group if row["phase"] == "phase2"), None)
        phase2_rows = [row for row in group if row["phase"] == "phase2"]
        candidate_rows.append({"candidate_id": candidate, "principal_anchor_family": "common_asci_anchor", "principal_K": 100, "principal_r": 10,
                              "phase2": phase2, "cross_budget_positive_K_count": sum((row.get("mean_excess_gain_Eh") or 0) > 0 for row in group),
                              "phase2_100_shot_successful_jobs": phase2["successful_support_job_count"] if phase2 else 0,
                              "phase2_100_shot_positive_jobs": sum(1 for row in phase2_rows if (row.get("mean_quantum_gain_Eh") or 0) > 1e-10),
                              "conclusion_scope": "candidate-specific; no physical claim"})
    (OUT / "candidate_fixed_budget_summary.json").write_text(json.dumps({"schema_version": 1, "rows": candidate_rows}, indent=2) + "\n", encoding="utf-8")
    (OUT / "candidate_fixed_budget_summary.md").write_text("# Candidate fixed-budget summary\n\nPrimary comparison uses independent Nexus jobs, common ASCI anchors, K=100, r=10. Cross-family and cross-budget rows remain available in the machine-readable statistics.\n", encoding="utf-8")

    loo = []
    for key, group in sorted(groups.items()):
        valid = [row for row in group if row.get("primary_valid") is True]
        if len(valid) < 2: continue
        values = [float(row["excess_gain_Eh"]) for row in valid]
        for dropped in valid:
            remaining = [float(row["excess_gain_Eh"]) for row in valid if row is not dropped]
            loo.append({"candidate_id": key[0], "phase": key[1], "anchor_family": key[2], "K": key[3], "r": key[4], "dropped_job": dropped["independent_job_label"], "remaining_mean_excess_gain_Eh": float(np.mean(remaining)), "full_mean_excess_gain_Eh": float(np.mean(values))})
    (OUT / "leave_one_job_out_analysis.json").write_text(json.dumps({"schema_version": 1, "rows": loo}, indent=2) + "\n", encoding="utf-8")

    gates = []
    for candidate in sorted({row["candidate_id"] for row in rows}):
        phase2_100 = [row for row in rows if row["candidate_id"] == candidate and row["phase"] == "phase2" and row["shots"] == 100 and row["anchor_family"] == "common_asci_anchor" and row["K"] == 100 and row["r"] == 10]
        valid = [row for row in phase2_100 if row.get("primary_valid") is True]
        gates.append({"candidate_id": candidate, "gate_1_raw_fixed_budget": len(valid) >= 4 and sum(float(row["quantum_gain_Eh"]) > 1e-10 for row in valid) >= 3 and float(np.mean([row["quantum_gain_Eh"] for row in valid])) > 0 if valid else False,
                      "gate_2_classical_superiority": bool(valid and float(np.mean([row["excess_gain_Eh"] for row in valid])) > 0),
                      "gate_3_cross_budget": bool(sum(float(row.get("excess_gain_Eh", 0.0)) > 0 for row in rows if row["candidate_id"] == candidate and row.get("primary_valid") is True) > 0),
                      "gate_4_support_sufficiency": len(valid) / max(len(phase2_100), 1) >= 0.8, "additional_job_justified": False})
    (OUT / "fixed_budget_scientific_gates.json").write_text(json.dumps({"schema_version": 1, "gates": gates, "additional_job_rule": "no new HQC until corrected gates are evaluated"}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"groups": len(out), "loo_rows": len(loo), "gates": gates}))


if __name__ == "__main__":
    main()
