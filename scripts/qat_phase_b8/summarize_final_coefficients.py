"""Compare reconstructed coefficients on the frozen B8 K10 spaces."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/qat_phase_b8_2fe2s"
NPZ = OUT / "B8_FINAL_COEFFICIENTS.npz"
MANIFESTS = {
    "C4_K10": ROOT / "results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0_determinants.json",
    "C5_K10": ROOT / "results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json",
    "G128_K10": ROOT / "results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json",
}


def determinant_key(item: dict) -> tuple[int, int]:
    return int(item["alpha"]), int(item["beta"])


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    archive = np.load(NPZ)
    determinants = {
        name: [determinant_key(x) for x in json.loads(path.read_text(encoding="utf-8"))["determinants"]]
        for name, path in MANIFESTS.items()
    }
    rows = {}
    for name, coeff in ((name, np.asarray(archive[name], dtype=float)) for name in MANIFESTS):
        order = np.argsort(-np.abs(coeff), kind="stable")
        rows[name] = {"count": int(len(coeff)), "l2_norm": float(np.linalg.norm(coeff)), "top_n": {}}
        for n in (100, 500, 1000, 5000):
            rows[name]["top_n"][str(n)] = [determinants[name][int(i)] for i in order[:n]]

    comparisons = {}
    names = list(MANIFESTS)
    for left_index, left in enumerate(names):
        for right in names[left_index + 1 :]:
            left_set = set(determinants[left])
            right_set = set(determinants[right])
            comparison = {"basis_intersection": len(left_set & right_set)}
            for n in (100, 500, 1000, 5000):
                a = set(rows[left]["top_n"][str(n)])
                b = set(rows[right]["top_n"][str(n)])
                comparison[f"top_{n}_coefficient_intersection"] = len(a & b)
                comparison[f"top_{n}_coefficient_jaccard"] = len(a & b) / len(a | b)
                shared = left_set & right_set
                comparison[f"{left}_top_{n}_mass_on_shared_basis"] = float(
                    np.sum([abs(archive[left][i]) ** 2 for i, d in enumerate(determinants[left]) if d in shared and i in set(np.argsort(-np.abs(archive[left]), kind="stable")[:n])])
                )
            comparisons[f"{left}__{right}"] = comparison

    payload = {
        "schema_version": 1,
        "status": "B8_FINAL_COEFFICIENT_COMPARISON_READY",
        "archive_sha256": sha256_file(NPZ),
        "spaces": {name: {"count": row["count"], "l2_norm": row["l2_norm"]} for name, row in rows.items()},
        "comparisons": comparisons,
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    (OUT / "B8_FINAL_COEFFICIENT_COMPARISON.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
