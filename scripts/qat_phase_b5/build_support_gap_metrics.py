"""Compute reference rank/mass and frozen-stream support metrics."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.determinants import get_hf_determinant

TARGET = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/correlations/support_gap_metrics.json"
DAVIDSON_ANALYSIS = ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_analysis.json"
STREAMS = {
    "H2_v2_25": ROOT / "results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_25/samples.npz",
    "H2_v2_50": ROOT / "results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_50/samples.npz",
    "H2_v3_confirm_01": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_01/samples.npz",
    "H2_v3_confirm_02": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_02/samples.npz",
    "H2_v3_confirm_03": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_03/samples.npz",
}


def main() -> int:
    target_rows = json.loads(TARGET.read_text(encoding="utf-8"))["target_determinants"]
    hf = get_hf_determinant(15, 15)
    target = {}
    rank_mass = Counter()
    mixed_mass = 0.0
    for row in target_rows:
        key = (int(row["alpha"]), int(row["beta"]))
        weight = float(row["absolute_coefficient"]) ** 2
        target[key] = {"weight": weight, "rank": int(row["excitation_rank_from_hf"])}
        rank_mass[min(int(row["excitation_rank_from_hf"]), 4)] += weight
        determinant_changed = int(row["alpha"]) != hf.alpha and int(row["beta"]) != hf.beta
        mixed_mass += weight * determinant_changed
    total_mass = sum(value["weight"] for value in target.values())
    stream_rows = []
    union = set()
    for label, path in STREAMS.items():
        with np.load(path, allow_pickle=False) as archive:
            samples = np.asarray(archive["samples"], dtype=bool)
        ordering, metadata = rank_quantum_samples(samples, nelec=(15, 15))
        support = {(d.alpha, d.beta) for d in ordering}
        hits = support & set(target)
        union |= hits
        stream_rows.append({
            "label": label,
            "artifact": str(path.relative_to(ROOT)),
            "shots": int(len(samples)),
            "valid_shots": int(metadata["valid_shots"]),
            "unique_valid": len(ordering),
            "target_hits_unique": len(hits),
            "target_coefficient_mass_fraction_within_proxy": sum(target[key]["weight"] for key in hits) / total_mass,
            "rank_counts_in_unique_hits": dict(Counter(str(target[key]["rank"]) for key in hits)),
            "mixed_spin_hits": sum(int(key[0] != hf.alpha and key[1] != hf.beta) for key in hits),
        })
    union_mass = sum(target[key]["weight"] for key in union)
    davidson = json.loads(DAVIDSON_ANALYSIS.read_text(encoding="utf-8")) if DAVIDSON_ANALYSIS.exists() else None
    payload = {
        "schema_version": 1,
        "status": "FROZEN_SUPPORT_GAP_METRICS",
        "system": "2fe_2s_30e_20o",
        "target_source": str(TARGET.relative_to(ROOT)),
        "target_definition": "B4 top-1000 non-HF selected-CI proxy",
        "target_size": len(target),
        "proxy_total_coefficient_mass": total_mass,
        "rank_counts": {str(rank): sum(1 for item in target.values() if item["rank"] == rank) for rank in range(1, 5)},
        "rank_coefficient_mass_fraction": {str(rank): rank_mass[rank] / total_mass for rank in range(1, 5)},
        "rank_4_plus_coefficient_mass_fraction": rank_mass[4] / total_mass,
        "mixed_spin_coefficient_mass_fraction": mixed_mass / total_mass,
        "historical_streams": stream_rows,
        "historical_union_unique_target_hits": len(union),
        "historical_union_target_coefficient_mass_fraction": union_mass / total_mass,
        "historical_union_rank_counts": dict(Counter(str(target[key]["rank"]) for key in union)),
        "historical_union_mixed_spin_hits": sum(int(key[0] != hf.alpha and key[1] != hf.beta) for key in union),
        "davidson_top512_reference": {
            "artifact": str(DAVIDSON_ANALYSIS.relative_to(ROOT)) if davidson else None,
            "status": davidson.get("status") if davidson else "NOT_IMPORTED",
            "support_size": davidson.get("support_size") if davidson else 0,
            "rank_counts": davidson.get("rank_counts", {}) if davidson else {},
            "rank_coefficient_weight_fraction_within_rediagonalized_support": (
                davidson.get("rank_coefficient_weight_fraction_within_rediagonalized_support", {})
                if davidson else {}
            ),
            "mixed_spin_coefficient_weight_fraction_within_rediagonalized_support": (
                davidson.get("mixed_spin_coefficient_weight_fraction_within_rediagonalized_support")
                if davidson else None
            ),
            "b4_proxy_overlap": davidson.get("b4_proxy_overlap", {}) if davidson else {},
            "interpretation": (
                "Separate public Davidson-derived support reference; its re-diagonalized support weights "
                "must not be merged with the B4 proxy coefficient mass."
            ),
        },
        "new_hqc": 0,
        "provider_calls": 0,
        "interpretation": "These are support and coefficient-mass diagnostics for the frozen B4 target proxy. They do not establish a converged target-state distribution or causal chemistry-design attribution.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "target_mass": total_mass, "union_hits": len(union), "union_mass_fraction": union_mass / total_mass}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
