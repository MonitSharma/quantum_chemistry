"""Analyze explicit TrimCI coefficient compactness and excitation structure."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    with np.load(out / "wavefunction.npz", allow_pickle=False) as data:
        alpha = np.asarray(data["alpha_bits"], dtype=np.uint64)
        beta = np.asarray(data["beta_bits"], dtype=np.uint64)
        coeff = np.asarray(data["coefficients"])
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    norb = int(result["wavefunction"]["n_orb"])
    dets = [Determinant(int(a[0]), int(b[0])) for a, b in zip(alpha, beta)]
    weights = np.abs(coeff) ** 2
    order = np.argsort(-weights, kind="stable")
    sorted_weights = weights[order]
    cumulative = np.cumsum(sorted_weights)
    thresholds = {}
    for label, threshold in (("90", .90), ("95", .95), ("99", .99), ("99.9", .999)):
        thresholds[label] = int(np.searchsorted(cumulative, threshold, side="left") + 1) if cumulative.size else None
    k_values = sorted(set([1, 10, 100, 1000, 10000, len(dets)]))
    mass = {str(k): float(cumulative[min(k, len(dets)) - 1]) for k in k_values if k > 0}
    n_alpha = dets[0].alpha.bit_count()
    n_beta = dets[0].beta.bit_count()
    hf = get_hf_determinant(n_alpha, n_beta)
    ranks = [d.excitation_rank(hf) for d in dets]
    alpha_ranks = [((d.alpha ^ hf.alpha).bit_count() // 2) for d in dets]
    beta_ranks = [((d.beta ^ hf.beta).bit_count() // 2) for d in dets]
    occupation = np.zeros((len(dets), 2 * norb), dtype=float)
    for i, d in enumerate(dets):
        for p in range(norb):
            occupation[i, p] = (d.alpha >> p) & 1
            occupation[i, norb + p] = (d.beta >> p) & 1
    mean = np.average(occupation, axis=0, weights=weights)
    centered = occupation - mean
    covariance = (centered * weights[:, None]).T @ centered
    payload = {
        "status": "PASS",
        "norb": norb,
        "basis_size": len(dets),
        "coefficient_norm": float(weights.sum()),
        "coefficient_mass_W_k": mass,
        "determinants_for_mass": thresholds,
        "excitation_rank_histogram": {str(k): ranks.count(k) for k in sorted(set(ranks))},
        "alpha_excitation_rank_histogram": {str(k): alpha_ranks.count(k) for k in sorted(set(alpha_ranks))},
        "beta_excitation_rank_histogram": {str(k): beta_ranks.count(k) for k in sorted(set(beta_ranks))},
        "mixed_spin_excitation_count": int(sum(a > 0 and b > 0 for a, b in zip(alpha_ranks, beta_ranks))),
        "weighted_occupation_mean": mean.tolist(),
        "weighted_occupation_covariance": covariance.tolist(),
        "top_determinants": [
            {"alpha": dets[i].alpha, "beta": dets[i].beta, "coefficient": float(coeff[i]), "weight": float(weights[i])}
            for i in order[: min(20, len(order))]
        ],
    }
    write_json(out / "COMPACTNESS.json", payload)
    print(json.dumps({k: payload[k] for k in ("basis_size", "coefficient_mass_W_k", "determinants_for_mass", "excitation_rank_histogram")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
