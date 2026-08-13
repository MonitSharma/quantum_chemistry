"""Turn saved DMRG observables/CSF samples into B5 correlation diagnostics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--one-pdm", type=Path, required=True)
    parser.add_argument("--two-pdm", type=Path, required=True)
    parser.add_argument("--csf-samples", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    one = np.asarray(np.load(args.one_pdm), dtype=float)
    two = np.asarray(np.load(args.two_pdm), dtype=float)
    sample = np.load(args.csf_samples)
    configurations = np.asarray(sample["configurations"])
    coefficients = np.asarray(sample["coefficients"])
    abs_coeff = np.abs(coefficients)
    weights = abs_coeff**2
    total_weight = float(np.sum(weights))

    # block2 SU2 samples are spatial-orbital CSF encodings, not alpha/beta
    # determinant rows. Preserve that fact and do not infer excitation ranks
    # from local CSF labels without a validated CSF-to-determinant transform.
    unique_values = np.unique(configurations)
    binary_like = bool(np.all(np.isin(unique_values, [0, 1])))
    occupation_sums = np.sum(configurations, axis=1)

    one_real = np.real_if_close(one).real
    occ = np.diag(one_real)
    density_covariance = np.zeros((one.shape[0], one.shape[0]), dtype=float)
    for i in range(one.shape[0]):
        for j in range(one.shape[0]):
            if i != j:
                density_covariance[i, j] = float(two[i, j, j, i] - occ[i] * occ[j])
    density_covariance = 0.5 * (density_covariance + density_covariance.T)

    top_sizes = [1000, 5000, 10000, 50000, 100000]
    top_rows = []
    order = np.argsort(-abs_coeff, kind="stable")
    for size in top_sizes:
        take = order[: min(size, len(order))]
        top_rows.append(
            {
                "requested": size,
                "available": int(len(take)),
                "coefficient_mass_within_extracted_samples": float(
                    np.sum(weights[take]) / total_weight if total_weight else 0.0
                ),
                "rank_distribution": None,
            }
        )

    iu = np.triu_indices(one.shape[0], k=1)
    edge_order = np.argsort(np.abs(density_covariance[iu]))[::-1]
    edge_sets = {}
    for count in (8, 16, 24, 32, 48, 64):
        take = edge_order[: min(count, len(edge_order))]
        edge_sets[str(count)] = [
            {
                "left": int(iu[0][index]),
                "right": int(iu[1][index]),
                "absolute_covariance": float(abs(density_covariance[iu][index])),
            }
            for index in take
        ]

    report = {
        "schema_version": 1,
        "status": "PARTIAL_MPS_CORRELATION_DIAGNOSTIC",
        "source_artifacts": {
            "one_pdm": {"path": str(args.one_pdm), "sha256": sha256_file(args.one_pdm)},
            "two_pdm": {"path": str(args.two_pdm), "sha256": sha256_file(args.two_pdm)},
            "csf_samples": {"path": str(args.csf_samples), "sha256": sha256_file(args.csf_samples)},
        },
        "representation": {
            "configuration_shape": list(configurations.shape),
            "unique_configuration_values": unique_values.tolist(),
            "binary_like": binary_like,
            "interpretation": "block2 SU2 CSF/spatial-orbital encoding; not an alpha/beta determinant vector",
            "local_label_sum_values": sorted(set(int(value) for value in occupation_sums.tolist()))[:20],
        },
        "extracted_coefficient_mass": {
            "raw_sum_abs_c_squared": total_weight,
            "normalized_to_extracted_samples": True,
            "rank_distribution": None,
            "top_sets": top_rows,
        },
        "occupation": {
            "one_rdm_diagonal": occ.tolist(),
            "density_covariance_definition": "<n_i n_j> - <n_i><n_j> from spin-summed spatial 2-RDM",
            "density_covariance": density_covariance.tolist(),
            "top_edges_by_absolute_covariance": edge_sets["24"],
            "edge_sets": edge_sets,
            "spin_resolved_status": "UNAVAILABLE_FROM_SU2_EXPORT",
        },
        "warnings": [
            "The MPS is partial/non-converged; these distributions are diagnostics, not a converged target-state certificate.",
            "The extracted CSF coefficient mass is normalized within the returned cutoff-truncated sample and must not be called full-wavefunction mass.",
            "Excitation-rank distributions are intentionally null because the SU2 local labels are not binary occupations.",
            "Alpha/beta and mixed-spin classifications require an SZ determinant/CSF representation or a validated spin-resolution transform.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output": str(args.out), "sample_count": len(coefficients), "extracted_mass": total_weight}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
