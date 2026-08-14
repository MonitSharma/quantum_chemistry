"""Derive a spin-resolved correlation graph from the diagnostic SU(2)->Sz expansion.

The input is a partial/non-converged DMRG diagnostic and is used only to choose
prospective orbital edges.  No determinant from the expansion is inserted into
quantum samples or recovery spaces.  A deterministic arithmetic hash split
provides a held-out stability check for the edge ranking.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NORB = 20
NQ = 40
DEFAULT_EXPANSION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/su2_sz_determinant_expansion_partial.npz"
DEFAULT_REPORT = ROOT / "results/qat_phase_b5_2fe2s/dmrg/su2_sz_determinant_expansion_partial.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def split_mask(alpha: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """Return True for the held-out fifth of determinant keys."""
    # The odd constants are fixed unsigned 64-bit mixers; only the modulo
    # class is used, so this is a deterministic key split rather than a
    # probability or coefficient operation.
    h = np.bitwise_xor(
        alpha * np.uint64(11400714819323198485),
        beta * np.uint64(14029467366897019727),
    )
    return (h % np.uint64(5)) == np.uint64(0)


def occupations(alpha: np.ndarray, beta: np.ndarray) -> np.ndarray:
    bits = np.arange(NORB, dtype=np.uint64)
    a = ((alpha[:, None] >> bits[None, :]) & np.uint64(1)).astype(float)
    b = ((beta[:, None] >> bits[None, :]) & np.uint64(1)).astype(float)
    return np.concatenate((a, b), axis=1)


def accumulate(
    alpha: np.ndarray,
    beta: np.ndarray,
    probability: np.ndarray,
    held_out: np.ndarray,
    chunk_size: int,
) -> tuple[float, np.ndarray, np.ndarray]:
    weight = 0.0
    first = np.zeros(NQ, dtype=float)
    second = np.zeros((NQ, NQ), dtype=float)
    for start in range(0, len(alpha), chunk_size):
        stop = min(start + chunk_size, len(alpha))
        selector = held_out[start:stop]
        if not np.any(selector):
            continue
        x = occupations(alpha[start:stop][selector], beta[start:stop][selector])
        w = probability[start:stop][selector]
        weight += float(w.sum())
        first += w @ x
        second += (x * w[:, None]).T @ x
    if weight <= 0.0:
        raise RuntimeError("correlation split has zero probability mass")
    mean = first / weight
    covariance = second / weight - np.outer(mean, mean)
    return weight, mean, covariance


def candidates(family: str) -> list[tuple[int, int]]:
    if family == "cross_spin":
        return [(left, NORB + right) for left in range(NORB) for right in range(NORB)]
    if family == "same_spin":
        return (
            [(left, right) for left in range(NORB) for right in range(left + 1, NORB)]
            + [(NORB + left, NORB + right) for left in range(NORB) for right in range(left + 1, NORB)]
        )
    if family == "combined":
        return candidates("cross_spin") + candidates("same_spin")
    raise ValueError(family)


def rank_edges(covariance: np.ndarray, family: str) -> list[tuple[int, int]]:
    return sorted(candidates(family), key=lambda edge: (-abs(float(covariance[edge])), edge[0], edge[1]))


def edge_record(edge: tuple[int, int], design: np.ndarray, validation: np.ndarray) -> dict:
    left, right = edge
    return {
        "left": int(left),
        "right": int(right),
        "design_covariance": float(design[left, right]),
        "validation_covariance": float(validation[left, right]),
        "absolute_design_covariance": float(abs(design[left, right])),
        "absolute_validation_covariance": float(abs(validation[left, right])),
        "sign_agreement": bool(
            design[left, right] == 0.0
            or validation[left, right] == 0.0
            or np.sign(design[left, right]) == np.sign(validation[left, right])
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expansion", type=Path, default=DEFAULT_EXPANSION)
    parser.add_argument("--expansion-report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--chunk-size", type=int, default=250_000)
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16, 24, 32, 48, 64])
    args = parser.parse_args()
    expansion = args.expansion if args.expansion.is_absolute() else ROOT / args.expansion
    report_path = args.expansion_report if args.expansion_report.is_absolute() else ROOT / args.expansion_report
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if args.chunk_size <= 0 or any(count <= 0 for count in args.counts):
        parser.error("chunk-size and counts must be positive")

    with np.load(expansion, allow_pickle=False) as archive:
        alpha = np.asarray(archive["alpha_strings"], dtype=np.uint64)
        beta = np.asarray(archive["beta_strings"], dtype=np.uint64)
        probability = np.asarray(archive["probabilities"], dtype=float)
    if alpha.shape != beta.shape or alpha.shape != probability.shape or alpha.ndim != 1:
        raise RuntimeError("expanded determinant arrays have inconsistent shapes")
    if not np.isclose(float(probability.sum()), 1.0, atol=1e-10):
        raise RuntimeError("expanded determinant probabilities are not normalized")

    held_out = split_mask(alpha, beta)
    design_weight, design_mean, design_covariance = accumulate(alpha, beta, probability, ~held_out, args.chunk_size)
    validation_weight, validation_mean, validation_covariance = accumulate(alpha, beta, probability, held_out, args.chunk_size)
    edge_sets: dict[str, dict[str, list[list[int]]]] = {}
    stability: dict[str, dict[str, list[dict]]] = {}
    for family in ("cross_spin", "same_spin", "combined"):
        ranked = rank_edges(design_covariance, family)
        edge_sets[family] = {str(count): [list(edge) for edge in ranked[:count]] for count in args.counts}
        stability[family] = {
            str(count): [edge_record(edge, design_covariance, validation_covariance) for edge in ranked[:count]]
            for count in args.counts
        }

    payload = {
        "schema_version": 1,
        "status": "ZERO_HQC_EXPANDED_DMRG_SPIN_GRAPH",
        "system": "2fe_2s_30e_20o",
        "source_expansion": str(expansion.relative_to(ROOT)),
        "source_expansion_sha256": sha256(expansion),
        "source_expansion_report": str(report_path.relative_to(ROOT)),
        "source_expansion_report_sha256": sha256(report_path),
        "source_mps_status": "partial_nonconverged_diagnostic",
        "source_captured_determinant_weight": float(json.loads(report_path.read_text(encoding="utf-8"))["captured_determinant_weight"]),
        "source_occupation_validation_max_abs_error": float(json.loads(report_path.read_text(encoding="utf-8"))["occupation_validation_max_abs_error"]),
        "orbital_convention": "alpha orbitals 0..19 then beta orbitals 20..39 in canonical FCIDUMP order",
        "edge_score": "absolute probability-weighted occupation covariance from expanded diagnostic determinants",
        "split_rule": "uint64 xor-mix of alpha/beta determinant keys modulo 5; class 0 held out",
        "determinants": int(len(probability)),
        "design_probability_mass": float(design_weight),
        "validation_probability_mass": float(validation_weight),
        "design_mean_occupation": design_mean.tolist(),
        "validation_mean_occupation": validation_mean.tolist(),
        "edge_sets": edge_sets,
        "held_out_edge_stability": stability,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit_at_generation": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "determinants": payload["determinants"],
        "design_probability_mass": payload["design_probability_mass"],
        "validation_probability_mass": payload["validation_probability_mass"],
        "top_cross_spin_edges": stability["cross_spin"][str(args.counts[0])],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
