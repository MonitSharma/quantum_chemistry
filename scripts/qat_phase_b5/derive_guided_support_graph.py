"""Derive a held-out, coefficient-weighted correlation graph from public support.

This is a zero-HQC design diagnostic.  The public guided support is split
deterministically by source-row index; only the design split defines edges.
The validation split is retained to measure whether the edge ranking is stable.
No guided determinant is added to a quantum proposal or recovery basis.
"""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
MANIFEST_PATH = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_support_manifest.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"
NORB = 20
NQ = 40
REQUESTED = (8, 16, 24, 32, 48, 64)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_rows() -> list[tuple[int, int, float]]:
    with CSV_PATH.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 512:
        raise ValueError(f"expected 512 support rows, found {len(rows)}")
    return [
        (bits_to_int(row["alpha"]), bits_to_int(row["beta"]), float(row["coefficient"]) ** 2)
        for row in rows
    ]


def weighted_covariance(rows: list[tuple[int, int, float]], total_weight: float) -> tuple[np.ndarray, float]:
    raw_weights = np.asarray([row[2] for row in rows], dtype=float)
    subset_weight = float(raw_weights.sum())
    weights = raw_weights / subset_weight
    occupations = np.zeros((len(rows), NQ), dtype=float)
    for index, (alpha, beta, _) in enumerate(rows):
        for orbital in range(NORB):
            occupations[index, orbital] = float((alpha >> orbital) & 1)
            occupations[index, NORB + orbital] = float((beta >> orbital) & 1)
    mean = weights @ occupations
    second = (occupations * weights[:, None]).T @ occupations
    covariance = second - np.outer(mean, mean)
    return covariance, subset_weight / total_weight


def split_rows(rows: list[tuple[int, int, float]]) -> tuple[list[tuple[int, int, float]], list[tuple[int, int, float]]]:
    """Hash-split determinants so coefficient-sorted CSV order cannot leak into the split."""
    design: list[tuple[int, int, float]] = []
    validation: list[tuple[int, int, float]] = []
    for alpha, beta, weight in rows:
        key = f"{alpha}:{beta}".encode("ascii")
        bucket = hashlib.sha256(key).digest()[0] % 5
        (validation if bucket == 0 else design).append((alpha, beta, weight))
    return design, validation


def rank_edges(covariance: np.ndarray, family: str) -> list[tuple[int, int]]:
    if family == "cross_spin":
        candidates = [(left, NORB + right) for left in range(NORB) for right in range(NORB)]
    elif family == "same_spin":
        candidates = [
            (left, right)
            for left in range(NORB)
            for right in range(left + 1, NORB)
        ] + [
            (NORB + left, NORB + right)
            for left in range(NORB)
            for right in range(left + 1, NORB)
        ]
    elif family == "combined":
        candidates = (
            [(left, NORB + right) for left in range(NORB) for right in range(NORB)]
            + [(left, right) for left in range(NORB) for right in range(left + 1, NORB)]
            + [(NORB + left, NORB + right) for left in range(NORB) for right in range(left + 1, NORB)]
        )
    else:
        raise ValueError(family)
    return sorted(
        candidates,
        key=lambda edge: (-abs(float(covariance[edge])), edge[0], edge[1]),
    )


def edge_rows(edges: list[tuple[int, int]], design: np.ndarray, validation: np.ndarray) -> list[dict]:
    return [
        {
            "left": left,
            "right": right,
            "design_covariance": float(design[left, right]),
            "validation_covariance": float(validation[left, right]),
            "absolute_design_covariance": float(abs(design[left, right])),
            "absolute_validation_covariance": float(abs(validation[left, right])),
            "sign_agreement": bool(design[left, right] == 0.0 or validation[left, right] == 0.0 or np.sign(design[left, right]) == np.sign(validation[left, right])),
        }
        for left, right in edges
    ]


def main() -> int:
    rows = load_rows()
    total_weight = float(sum(row[2] for row in rows))
    design_rows, validation_rows = split_rows(rows)
    design_covariance, design_norm = weighted_covariance(design_rows, total_weight)
    validation_covariance, validation_norm = weighted_covariance(validation_rows, total_weight)
    edge_sets: dict[str, dict[str, list[list[int]]]] = {}
    stability: dict[str, dict[str, list[dict]]] = {}
    for family in ("cross_spin", "same_spin", "combined"):
        ranked = rank_edges(design_covariance, family)
        edge_sets[family] = {
            str(requested): [list(edge) for edge in ranked[:requested]]
            for requested in REQUESTED
        }
        stability[family] = {
            str(requested): edge_rows(ranked[:requested], design_covariance, validation_covariance)
            for requested in REQUESTED
        }
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    payload = {
        "schema_version": 1,
        "status": "ZERO_HQC_GUIDED_SUPPORT_CORRELATION_GRAPH",
        "system": "2fe_2s_30e_20o",
        "source_csv": str(CSV_PATH.relative_to(ROOT)),
        "source_csv_sha256": sha256(CSV_PATH),
        "source_commit": manifest["source_commit"],
        "split_rule": "sha256(f'{alpha}:{beta}').digest()[0] modulo 5; bucket 0 is validation and all others are design",
        "design_rows": len(design_rows),
        "validation_rows": len(validation_rows),
        "design_coefficient_mass_fraction": design_norm,
        "validation_coefficient_mass_fraction": validation_norm,
        "orbital_convention": "alpha orbitals 0..19 then beta orbitals 20..39",
        "edge_score": "absolute coefficient-weighted occupation covariance computed on design split",
        "edge_sets": edge_sets,
        "held_out_edge_stability": stability,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit_at_generation": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "design_rows": len(design_rows), "validation_rows": len(validation_rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
