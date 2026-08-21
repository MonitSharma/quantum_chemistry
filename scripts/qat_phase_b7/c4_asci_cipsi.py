"""Deterministic, control-independent ASCI/CIPSI proposal construction.

This module deliberately has no imports of B6/B7 results, Dice archives, or
other control manifests.  It is a proposal generator, not a K=10,000 runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import (
    _diagonal,
    build_sparse_hamiltonian,
    iter_connected_excitations,
    joint_matrix_element,
    solve_sparse_ground_state,
)
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash

ROOT = Path(__file__).resolve().parents[2]
NORB = 20
NELEC = (15, 15)
ANCHOR_SIZE = 500
TARGET_SIZE = 10_000
BATCH_SIZE = 1_000
COEFFICIENT_CORE = 1_000
METHOD = "EN_TOP_B"
MAX_ITERATIONS = 12
DENOMINATOR_FLOOR = 1e-12
CONTROL = "C4_ASCI_CIPSI"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
INTEGRALS = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz"
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
ALGORITHM_VERSION = "c4-asci-cipsi-v1"


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def det_dict(det: Determinant) -> dict[str, int]:
    return {"alpha": int(det.alpha), "beta": int(det.beta)}


def load_canonical_integrals() -> tuple[np.ndarray, np.ndarray, float]:
    if sha256_path(FCIDUMP) != EXPECTED_FCIDUMP_SHA256:
        raise ValueError("canonical FCIDUMP SHA256 mismatch")
    with np.load(INTEGRALS, allow_pickle=False) as data:
        h1e = np.asarray(data["h1e"], dtype=float)
        eri = np.asarray(data["eri"], dtype=float)
        ecore = float(data["ecore"])
    if h1e.shape != (NORB, NORB) or eri.shape != (NORB, NORB, NORB, NORB):
        raise ValueError("canonical integral dimensions are not 20-orbital")
    return h1e, eri, ecore


def safe_importance(numerator: float, energy: float, diagonal: float) -> float:
    """The frozen external importance rule, including its denominator floor."""
    return abs(float(numerator)) / max(abs(float(energy) - float(diagonal)), DENOMINATOR_FLOOR)


def accumulate_external_importance(
    selected: list[Determinant],
    coefficients: np.ndarray,
    energy: float,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
) -> tuple[dict[Determinant, float], dict[str, int], dict[str, float]]:
    """Accumulate g_a over every connected parent without candidate pruning."""
    started = time.perf_counter()
    selected_set = set(selected)
    numerators: dict[Determinant, float] = {}
    raw = 0
    coupling_evaluations = 0
    for parent, coefficient in zip(selected, coefficients):
        for excitation in iter_connected_excitations(parent, NORB, include_doubles=True):
            raw += 1
            candidate = excitation.target
            coupling = joint_matrix_element(parent, candidate, NORB, h1e, eri, ecore)
            coupling_evaluations += 1
            if candidate not in selected_set:
                numerators[candidate] = numerators.get(candidate, 0.0) + float(coupling) * float(coefficient)
    generated_finished = time.perf_counter()
    diagonal_cache: dict[Determinant, float] = {}
    scores: dict[Determinant, float] = {}
    for candidate, numerator in numerators.items():
        diagonal_cache[candidate] = _diagonal(candidate, NORB, h1e, eri, ecore)
        scores[candidate] = safe_importance(numerator, energy, diagonal_cache[candidate])
    scored_finished = time.perf_counter()
    return scores, {
        "raw_connected_candidates": raw,
        "unique_external_candidates": len(numerators),
        "passing_candidates": len(scores),
        "coupling_evaluations": coupling_evaluations,
        "diagonal_evaluations": len(diagonal_cache),
    }, {
        "candidate_generation_s": generated_finished - started,
        "score_s": scored_finished - generated_finished,
    }


def select_next_basis(
    selected: list[Determinant],
    coefficients: np.ndarray,
    external_scores: dict[Determinant, float],
) -> list[Determinant]:
    """Rank current and external candidates together, retaining HF exactly."""
    hf = get_hf_determinant(*NELEC)
    scores = {det: abs(float(coeff)) for det, coeff in zip(selected, coefficients)}
    scores.update(external_scores)
    ranked = sorted((det for det in scores if det != hf), key=lambda det: (-scores[det], det.alpha, det.beta))
    result = [hf] + ranked[: ANCHOR_SIZE - 1]
    if len(result) < ANCHOR_SIZE:
        raise ValueError("C4 candidate pool did not provide 500 determinants")
    return result


def _peak_rss() -> int | None:
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except Exception:
        return None


def _rank_summary(determinants: list[Determinant]) -> dict[str, int | float]:
    hf = get_hf_determinant(*NELEC)
    ranks = [det.excitation_rank(hf) for det in determinants]
    mixed = sum(det.alpha != hf.alpha and det.beta != hf.beta for det in determinants)
    high = sum(rank >= 3 for rank in ranks)
    return {
        "rank_counts": {str(rank): ranks.count(rank) for rank in range(5)},
        "rank_ge_3_count": high,
        "rank_ge_3_fraction": high / len(ranks),
        "mixed_spin_count": mixed,
        "mixed_spin_fraction": mixed / len(ranks),
    }


@dataclass
class C4Result:
    determinants: list[Determinant]
    energy: float
    residual: float
    records: list[dict]
    proposal_cost: dict
    termination_status: str


def replay_variational_energy(
    determinants: list[Determinant],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
) -> tuple[float, float]:
    """Independently reconstruct the frozen-space Rayleigh minimum and residual."""
    matrix, _ = build_sparse_hamiltonian(determinants, NORB, h1e, eri, ecore, NELEC)
    energy, _coefficients, residual = solve_sparse_ground_state(matrix)
    return energy, residual


def generate_c4(
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    *,
    max_iterations: int = MAX_ITERATIONS,
) -> C4Result:
    if max_iterations < 1:
        raise ValueError("max_iterations must be positive")
    selected = [get_hf_determinant(*NELEC)]
    records: list[dict] = []
    total = {"coupling_evaluations": 0, "diagonal_evaluations": 0, "raw_connected_generation": 0, "unique_external_candidates_processed": 0, "diagonalizations": 0, "proposal_wall_time_s": 0.0, "peak_rss_bytes": 0}
    termination = "iteration_cap"
    final_energy = final_residual = float("nan")
    for iteration in range(1, max_iterations + 1):
        iteration_started = time.perf_counter()
        matrix, build_stats = build_sparse_hamiltonian(selected, NORB, h1e, eri, ecore, NELEC)
        diagonalization_started = time.perf_counter()
        old_energy, old_coefficients, _ = solve_sparse_ground_state(matrix)
        diagonalization_s = time.perf_counter() - diagonalization_started
        external_scores, counts, timings = accumulate_external_importance(selected, old_coefficients, old_energy, h1e, eri, ecore)
        merge_started = time.perf_counter()
        new_selected = select_next_basis(selected, old_coefficients, external_scores)
        merge_s = time.perf_counter() - merge_started
        new_matrix, new_build_stats = build_sparse_hamiltonian(new_selected, NORB, h1e, eri, ecore, NELEC)
        diagonalization_started = time.perf_counter()
        final_energy, new_coefficients, final_residual = solve_sparse_ground_state(new_matrix)
        diagonalization_s += time.perf_counter() - diagonalization_started
        total["coupling_evaluations"] += counts["coupling_evaluations"]
        total["diagonal_evaluations"] += counts["diagonal_evaluations"]
        total["raw_connected_generation"] += counts["raw_connected_candidates"]
        total["unique_external_candidates_processed"] += counts["unique_external_candidates"]
        total["diagonalizations"] += 2
        total["proposal_wall_time_s"] += time.perf_counter() - iteration_started
        total["peak_rss_bytes"] = max(total["peak_rss_bytes"], _peak_rss() or 0)
        changed = int(new_selected != selected)
        record = {
            "iteration": iteration,
            "selected_basis_size": len(new_selected),
            "variational_energy_Eh": final_energy,
            "residual_norm": final_residual,
            "parent_core_determinants": len(selected),
            **counts,
            "candidate_generation_wall_time_s": timings["candidate_generation_s"],
            "dedup_merge_wall_time_s": merge_s,
            "score_wall_time_s": timings["score_s"],
            "hamiltonian_build_wall_time_s": build_stats.wall_time_s + new_build_stats.wall_time_s,
            "diagonalization_wall_time_s": diagonalization_s,
            "total_iteration_wall_time_s": time.perf_counter() - iteration_started,
            "peak_rss_bytes": _peak_rss(),
            "basis_hash": ordered_determinant_hash(new_selected),
            "basis_changed": changed,
            "overlap_with_previous": len(set(new_selected) & set(selected)),
            "termination_status": "iteration_in_progress",
        }
        records.append(record)
        selected = new_selected
        if not changed:
            termination = "converged_identical_basis"
            records[-1]["termination_status"] = termination
            break
    if records:
        records[-1]["termination_status"] = termination
    total["total_coupling_evaluations"] = total.pop("coupling_evaluations")
    total["total_diagonal_evaluations"] = total.pop("diagonal_evaluations")
    total["total_raw_connected_generation"] = total.pop("raw_connected_generation")
    total["total_unique_external_candidates_processed"] = total.pop("unique_external_candidates_processed")
    total["total_diagonalizations"] = total.pop("diagonalizations")
    total["total_proposal_wall_time_s"] = total.pop("proposal_wall_time_s")
    return C4Result(selected, final_energy, final_residual, records, total, termination)


def source_proposal_hash(determinants: list[Determinant]) -> str:
    return canonical_sha256({
        "algorithm_version": ALGORITHM_VERSION,
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "parameters": {"anchor_size": ANCHOR_SIZE, "target_size": TARGET_SIZE, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD, "denominator_floor": DENOMINATOR_FLOOR, "max_iterations": MAX_ITERATIONS, "nelec": NELEC, "norb": NORB, "tie_breaking": "score descending, alpha integer, beta integer"},
        "ordered_determinants": [det_dict(det) for det in determinants],
    })


def write_artifacts(result: C4Result, archive_path: Path, manifest_path: Path) -> None:
    archive_path = archive_path.resolve(); manifest_path = manifest_path.resolve()
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(archive_path, **{CONTROL: np.asarray([det.to_sqd_convention(NORB) for det in result.determinants], dtype=np.uint8)})
    ordered_hash = ordered_determinant_hash(result.determinants)
    payload = {
        "schema_version": 1, "status": "B7_C4_ASCI_CIPSI_READY", "control": CONTROL, "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256, "archive": archive_path.relative_to(ROOT).as_posix(), "archive_candidate": CONTROL,
        "archive_sha256": sha256_path(archive_path), "anchor_size": ANCHOR_SIZE, "target_size": TARGET_SIZE, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD,
        "initial_anchor_hash": ordered_hash, "source_proposal_hash": source_proposal_hash(result.determinants), "determinants": [det_dict(det) for det in result.determinants],
        "algorithm": {"identity": "deterministic iterative multireference ASCI/CIPSI", "version": ALGORITHM_VERSION, "external_score": "abs(sum_i H_ai*c_i) / max(abs(E_t-H_aa), 1e-12)", "current_score": "abs(c_i)", "hf_always_retained": True, "tie_breaking": "score descending, alpha integer, beta integer", "max_iterations": MAX_ITERATIONS, "denominator_floor": DENOMINATOR_FLOOR, "randomness": "none"},
        "termination_status": result.termination_status, "iteration_history": result.records, "proposal_cost": result.proposal_cost, "final_anchor_energy_Eh": result.energy, "final_anchor_residual_norm": result.residual, "rank_summary": _rank_summary(result.determinants),
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0, "source_generation": "canonical Hamiltonian and HF only", "environment": {"python": platform.python_version(), "platform": platform.platform()},
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive-output", type=Path, required=True)
    parser.add_argument("--manifest-output", type=Path, required=True)
    args = parser.parse_args()
    h1e, eri, ecore = load_canonical_integrals()
    result = generate_c4(h1e, eri, ecore)
    if len(result.determinants) != ANCHOR_SIZE or result.determinants[0] != get_hf_determinant(*NELEC):
        raise RuntimeError("C4 final basis invariant failed")
    write_artifacts(result, args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output, args.manifest_output if args.manifest_output.is_absolute() else ROOT / args.manifest_output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
