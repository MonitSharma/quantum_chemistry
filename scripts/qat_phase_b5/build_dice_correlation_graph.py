"""Build held-out weighted occupation-covariance graphs from Dice support."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NORB = 20


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = []
        for row in csv.DictReader(handle):
            alpha_key = "alpha_bits" if "alpha_bits" in row else "alpha"
            beta_key = "beta_bits" if "beta_bits" in row else "beta"
            rows.append({"alpha": bits_to_int(row[alpha_key]), "beta": bits_to_int(row[beta_key]), "coefficient": float(row["coefficient"])})
    return rows


def occupation(rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    matrix = np.zeros((len(rows), 2 * NORB), dtype=np.float64)
    coefficients = np.empty(len(rows), dtype=np.float64)
    for index, row in enumerate(rows):
        matrix[index, :NORB] = [(row["alpha"] >> orbital) & 1 for orbital in range(NORB)]
        matrix[index, NORB:] = [(row["beta"] >> orbital) & 1 for orbital in range(NORB)]
        coefficients[index] = row["coefficient"]
    return matrix, coefficients


def edge_sets(covariance: np.ndarray) -> dict[str, dict[str, list[list[int]]]]:
    families = {
        "cross_spin": [(i, NORB + j) for i in range(NORB) for j in range(NORB)],
        "same_spin": [(i, j) for block in (0, NORB) for i in range(block, block + NORB) for j in range(i + 1, block + NORB)],
        "combined": [(i, j) for i in range(2 * NORB) for j in range(i + 1, 2 * NORB)],
    }
    requested = (8, 16, 24, 32, 48, 64)
    output: dict[str, dict[str, list[list[int]]]] = {}
    for family, candidates in families.items():
        ranked = sorted(candidates, key=lambda edge: (-abs(float(covariance[edge[0], edge[1]])), edge))
        output[family] = {str(count): [list(edge) for edge in ranked[:count]] for count in requested}
    return output


def stability(covariance_design: np.ndarray, covariance_validation: np.ndarray, sets: dict[str, dict[str, list[list[int]]]]) -> dict:
    result = {}
    for family, counts in sets.items():
        result[family] = {}
        for count, edges in counts.items():
            rows = []
            for left, right in edges:
                design = float(covariance_design[left, right])
                validation = float(covariance_validation[left, right])
                rows.append({"left": left, "right": right, "design_covariance": design, "validation_covariance": validation, "absolute_design_covariance": abs(design), "absolute_validation_covariance": abs(validation), "sign_agreement": bool(np.sign(design) == np.sign(validation))})
            result[family][count] = rows
    return result


def weighted_covariance(matrix: np.ndarray, weights: np.ndarray) -> np.ndarray:
    weights = np.asarray(weights, dtype=np.float64)
    weights = weights / weights.sum()
    mean = weights @ matrix
    second = (matrix * weights[:, None]).T @ matrix
    return second - np.outer(mean, mean)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results/qat_phase_b5_2fe2s/correlations/dice_support_correlation_graph.json")
    args = parser.parse_args()
    support = args.support if args.support.is_absolute() else ROOT / args.support
    output = args.output if args.output.is_absolute() else ROOT / args.output
    rows = load_rows(support)
    design, validation = rows[0::2], rows[1::2]
    design_matrix, design_coefficients = occupation(design)
    validation_matrix, validation_coefficients = occupation(validation)
    design_covariance = weighted_covariance(design_matrix, design_coefficients ** 2)
    validation_covariance = weighted_covariance(validation_matrix, validation_coefficients ** 2)
    sets = edge_sets(design_covariance)
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_CORRELATION_GRAPH",
        "system": "2fe_2s_30e_20o",
        "source_csv": str(support.relative_to(ROOT)),
        "source_csv_sha256": sha256(support),
        "split_rule": "alternating ranked Dice rows; design rows define edge ranking and validation rows are held out",
        "design_rows": len(design),
        "validation_rows": len(validation),
        "design_coefficient_mass_fraction": float(np.sum(design_coefficients ** 2) / np.sum(np.asarray([row["coefficient"] for row in rows]) ** 2)),
        "validation_coefficient_mass_fraction": float(np.sum(validation_coefficients ** 2) / np.sum(np.asarray([row["coefficient"] for row in rows]) ** 2)),
        "orbital_convention": "q0..q19 alpha; q20..q39 beta",
        "edge_score": "absolute weighted occupation covariance within the Dice design split",
        "edge_sets": sets,
        "held_out_edge_stability": stability(design_covariance, validation_covariance, sets),
        "provider_calls": 0,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output.relative_to(ROOT)), "design_rows": len(design), "validation_rows": len(validation), "cross_spin_top8": sets["cross_spin"]["8"]}, indent=2))


if __name__ == "__main__":
    main()
