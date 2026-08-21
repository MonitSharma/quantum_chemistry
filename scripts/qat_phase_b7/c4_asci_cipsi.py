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
    generate_candidate_partials,
    iter_connected_excitations,
    joint_matrix_element,
    solve_sparse_ground_state,
)
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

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
EXPECTED_INTEGRALS_SHA256 = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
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
    if sha256_path(INTEGRALS) != EXPECTED_INTEGRALS_SHA256:
        raise ValueError("canonical integral NPZ SHA256 mismatch")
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
    *,
    workers: int = 1,
    diagonal_cache: dict[Determinant, float] | None = None,
) -> tuple[dict[Determinant, float], dict[str, int], dict[str, float]]:
    """Accumulate g_a over every connected parent without candidate pruning."""
    started = time.perf_counter()
    selected_set = set(selected)
    candidates, generation_stats = generate_candidate_partials(
        [(i, det, float(coeff)) for i, (det, coeff) in enumerate(zip(selected, coefficients))], NORB, h1e, eri, ecore,
        workers=workers, current=selected_set,
    )
    generated_finished = time.perf_counter()
    diagonal_cache = diagonal_cache if diagonal_cache is not None else {}
    scores: dict[Determinant, float] = {}
    diagonal_requests = 0
    diagonal_cache_hits = 0
    diagonal_evaluations_actual = 0
    for candidate, (_hci, numerator) in candidates.items():
        diagonal_requests += 1
        if candidate in diagonal_cache:
            diagonal_cache_hits += 1
        else:
            diagonal_cache[candidate] = _diagonal(candidate, NORB, h1e, eri, ecore)
            diagonal_evaluations_actual += 1
        scores[candidate] = safe_importance(numerator, energy, diagonal_cache[candidate])
    scored_finished = time.perf_counter()
    return scores, {
        "raw_connected_candidates": generation_stats["generated"],
        "unique_external_candidates": len(candidates),
        "passing_candidates": len(scores),
        "coupling_evaluations": generation_stats["generated"],
        "diagonal_requests": diagonal_requests,
        "diagonal_cache_hits": diagonal_cache_hits,
        "diagonal_evaluations_actual": diagonal_evaluations_actual,
        "diagonal_evaluations": diagonal_evaluations_actual,
        "parent_determinants_processed": len(selected),
    }, {
        "candidate_generation_s": generation_stats["candidate_generation_s"],
        "merge_s": generation_stats["merge_s"],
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
    buckets = {str(bucket): sum(rank == bucket for rank in ranks) for bucket in range(4)}
    buckets["4"] = sum(rank >= 4 for rank in ranks)
    high = buckets["3"] + buckets["4"]
    return {
        "determinant_count": len(ranks),
        "rank_counts": buckets,
        "rank_3_plus_count": high,
        "rank_3_plus_fraction": high / len(ranks),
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
    """Independently reconstruct the frozen-space energy with dense Slater-Condon H."""
    matrix = np.asarray(build_hamiltonian_matrix(determinants, NORB, h1e, eri, ecore), dtype=float)
    eigenvalues, eigenvectors = np.linalg.eigh(matrix)
    coefficients = np.asarray(eigenvectors[:, 0], dtype=float)
    eigenvalue = float(eigenvalues[0])
    rayleigh = float(coefficients @ matrix @ coefficients / (coefficients @ coefficients))
    residual = float(np.linalg.norm(matrix @ coefficients - rayleigh * coefficients))
    if abs(eigenvalue - rayleigh) > 1e-12:
        raise ValueError("independent replay Rayleigh quotient mismatch")
    return rayleigh, residual


def _checkpoint_payload(
    selected: list[Determinant], records: list[dict], cost: dict, cache: dict[Determinant, float],
    completed_iteration: int, energy: float, residual: float, workers: int, execution_commit: str | None, max_iterations: int,
) -> dict:
    return {
        "schema_version": 1, "control": CONTROL, "algorithm_version": ALGORITHM_VERSION,
        "execution_commit": execution_commit, "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "canonical_integrals_npz_sha256": EXPECTED_INTEGRALS_SHA256, "norb": NORB, "nelec": list(NELEC),
        "anchor_size": ANCHOR_SIZE, "denominator_floor": DENOMINATOR_FLOOR, "max_iterations": max_iterations,
        "tie_breaking": "score descending, alpha integer, beta integer", "workers": workers,
        "external_score": "abs(sum_i H_ai*c_i) / max(abs(E_t-H_aa), 1e-12)", "current_score": "abs(c_i)",
        "hf_retention": True, "completed_iteration": completed_iteration,
        "selected_determinants": [det_dict(det) for det in selected], "basis_hash": ordered_determinant_hash(selected),
        "variational_energy_Eh": energy, "residual_norm": residual, "iteration_history": records,
        "cumulative_proposal_cost": cost,
        "diagonal_cache": {f"{det.alpha}:{det.beta}": value for det, value in cache.items()},
        "proposal_definition_parameters": {"target_size": TARGET_SIZE, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD},
        "termination_status": records[-1]["termination_status"] if records else "iteration_in_progress",
    }


def _validate_checkpoint(payload: dict, *, max_iterations: int, execution_commit: str | None) -> tuple[list[Determinant], list[dict], dict, dict[Determinant, float], int, float, float]:
    immutable = {
        "control": CONTROL, "algorithm_version": ALGORITHM_VERSION, "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "canonical_integrals_npz_sha256": EXPECTED_INTEGRALS_SHA256, "norb": NORB, "nelec": list(NELEC),
        "anchor_size": ANCHOR_SIZE, "denominator_floor": DENOMINATOR_FLOOR, "max_iterations": max_iterations,
        "tie_breaking": "score descending, alpha integer, beta integer", "external_score": "abs(sum_i H_ai*c_i) / max(abs(E_t-H_aa), 1e-12)",
        "current_score": "abs(c_i)", "hf_retention": True,
    }
    for key, expected in immutable.items():
        if payload.get(key) != expected:
            raise ValueError(f"incompatible C4 checkpoint field: {key}")
    if execution_commit is not None and payload.get("execution_commit") not in (None, execution_commit):
        raise ValueError("incompatible C4 checkpoint execution commit")
    selected = [Determinant(int(item["alpha"]), int(item["beta"])) for item in payload.get("selected_determinants", [])]
    if not selected or len(selected) > ANCHOR_SIZE or len(set(selected)) != len(selected):
        raise ValueError("invalid C4 checkpoint determinant list")
    for det in selected:
        det.validate(NORB, NELEC)
    if payload.get("basis_hash") != ordered_determinant_hash(selected):
        raise ValueError("C4 checkpoint basis hash mismatch")
    cache = {}
    for key, value in (payload.get("diagonal_cache") or {}).items():
        alpha, beta = key.split(":", 1)
        cache[Determinant(int(alpha), int(beta))] = float(value)
    return selected, payload.get("iteration_history", []), payload.get("cumulative_proposal_cost", {}), cache, int(payload["completed_iteration"]), float(payload["variational_energy_Eh"]), float(payload["residual_norm"])


def generate_c4(
    h1e: np.ndarray, eri: np.ndarray, ecore: float, *, max_iterations: int = MAX_ITERATIONS,
    workers: int = 1, checkpoint_path: Path | None = None, resume: bool = False,
    execution_commit: str | None = None, progress: bool = True,
) -> C4Result:
    if max_iterations < 1 or max_iterations > MAX_ITERATIONS:
        raise ValueError("C4 max_iterations must be between 1 and the frozen cap of 12")
    if workers < 1:
        raise ValueError("workers must be positive")
    if resume and checkpoint_path is None:
        raise ValueError("--resume requires an explicit checkpoint path")
    if resume:
        payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        selected, records, total, diagonal_cache, completed, final_energy, final_residual = _validate_checkpoint(payload, max_iterations=max_iterations, execution_commit=execution_commit)
        if payload.get("termination_status") in {"converged_identical_basis", "iteration_cap"}:
            return C4Result(selected, final_energy, final_residual, records, total, payload["termination_status"])
        start_iteration = completed + 1
    else:
        selected = [get_hf_determinant(*NELEC)]; records = []
        total = {"total_parent_determinants_processed": 0, "total_raw_connected_candidates": 0, "total_coupling_evaluations": 0, "total_unique_external_candidates_processed": 0, "total_diagonal_requests": 0, "total_diagonal_evaluations_actual": 0, "total_diagonal_cache_hits": 0, "total_hamiltonian_builds": 0, "total_diagonalizations": 0, "total_candidate_generation_s": 0.0, "total_merge_s": 0.0, "total_score_s": 0.0, "total_hamiltonian_build_s": 0.0, "total_diagonalization_s": 0.0, "total_proposal_wall_time_s": 0.0, "peak_rss_bytes": 0}
        diagonal_cache = {}; start_iteration = 1; final_energy = final_residual = float("nan")
    termination = "iteration_cap"
    for iteration in range(start_iteration, max_iterations + 1):
        iteration_started = time.perf_counter()
        matrix, build_stats = build_sparse_hamiltonian(selected, NORB, h1e, eri, ecore, NELEC)
        total["total_hamiltonian_builds"] += 1; total["total_hamiltonian_build_s"] += build_stats.wall_time_s
        diagonalization_started = time.perf_counter(); old_energy, old_coefficients, _ = solve_sparse_ground_state(matrix); diagonalization_s = time.perf_counter() - diagonalization_started
        total["total_diagonalizations"] += 1; total["total_diagonalization_s"] += diagonalization_s
        external_scores, counts, timings = accumulate_external_importance(selected, old_coefficients, old_energy, h1e, eri, ecore, workers=workers, diagonal_cache=diagonal_cache)
        merge_started = time.perf_counter(); new_selected = select_next_basis(selected, old_coefficients, external_scores); merge_s = time.perf_counter() - merge_started
        new_matrix, new_build_stats = build_sparse_hamiltonian(new_selected, NORB, h1e, eri, ecore, NELEC)
        total["total_hamiltonian_builds"] += 1; total["total_hamiltonian_build_s"] += new_build_stats.wall_time_s
        diagonalization_started = time.perf_counter(); final_energy, _new_coefficients, final_residual = solve_sparse_ground_state(new_matrix); diagonalization_s += time.perf_counter() - diagonalization_started
        total["total_diagonalizations"] += 1; total["total_diagonalization_s"] += diagonalization_s
        total["total_parent_determinants_processed"] += counts["parent_determinants_processed"]
        total["total_raw_connected_candidates"] += counts["raw_connected_candidates"]
        total["total_coupling_evaluations"] += counts["coupling_evaluations"]
        total["total_unique_external_candidates_processed"] += counts["unique_external_candidates"]
        total["total_diagonal_requests"] += counts["diagonal_requests"]; total["total_diagonal_evaluations_actual"] += counts["diagonal_evaluations_actual"]; total["total_diagonal_cache_hits"] += counts["diagonal_cache_hits"]
        total["total_candidate_generation_s"] += timings["candidate_generation_s"]; total["total_merge_s"] += merge_s + timings["merge_s"]; total["total_score_s"] += timings["score_s"]; total["total_proposal_wall_time_s"] += time.perf_counter() - iteration_started; total["peak_rss_bytes"] = max(total["peak_rss_bytes"], _peak_rss() or 0)
        overlap = len(set(new_selected) & set(selected)); changed = int(new_selected != selected); basis_changed_count = 500 - overlap if len(new_selected) == len(selected) == 500 else len(new_selected) - overlap
        record = {"iteration": iteration, "selected_basis_size": len(new_selected), "variational_energy_Eh": final_energy, "residual_norm": final_residual, "parent_core_determinants": len(selected), **counts, "candidate_generation_wall_time_s": timings["candidate_generation_s"], "dedup_merge_wall_time_s": merge_s + timings["merge_s"], "score_wall_time_s": timings["score_s"], "hamiltonian_build_wall_time_s": build_stats.wall_time_s + new_build_stats.wall_time_s, "diagonalization_wall_time_s": diagonalization_s, "total_iteration_wall_time_s": time.perf_counter() - iteration_started, "peak_rss_bytes": _peak_rss(), "basis_hash": ordered_determinant_hash(new_selected), "basis_changed": bool(changed), "basis_changed_count": basis_changed_count, "overlap_count": overlap, "overlap_fraction": overlap / min(len(new_selected), len(selected)), "termination_status": "iteration_in_progress"}
        records.append(record); selected = new_selected
        if not changed: termination = "converged_identical_basis"; record["termination_status"] = termination
        elif iteration == max_iterations: record["termination_status"] = termination
        if progress: print(json.dumps(record, sort_keys=True), flush=True)
        if checkpoint_path is not None:
            checkpoint_path.parent.mkdir(parents=True, exist_ok=True); checkpoint_path.write_text(json.dumps(_checkpoint_payload(selected, records, total, diagonal_cache, iteration, final_energy, final_residual, workers, execution_commit, max_iterations), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if not changed: break
    if total["total_diagonal_requests"] != total["total_diagonal_evaluations_actual"] + total["total_diagonal_cache_hits"]:
        raise RuntimeError("C4 diagonal cache accounting invariant failed")
    return C4Result(selected, final_energy, final_residual, records, total, termination)


def source_proposal_hash(determinants: list[Determinant]) -> str:
    """Established B7 contract: canonical JSON hash of ordered determinants only."""
    return canonical_sha256([det_dict(det) for det in determinants])


def proposal_definition_hash(determinants: list[Determinant]) -> str:
    """Bind C4 algorithm, numerical inputs, policy, and ordered anchor."""
    return canonical_sha256({
        "algorithm_version": ALGORITHM_VERSION,
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256,
        "canonical_integrals_npz_sha256": EXPECTED_INTEGRALS_SHA256,
        "parameters": {"anchor_size": ANCHOR_SIZE, "target_size": TARGET_SIZE, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD, "denominator_floor": DENOMINATOR_FLOOR, "max_iterations": MAX_ITERATIONS, "nelec": NELEC, "norb": NORB, "tie_breaking": "score descending, alpha integer, beta integer"},
        "hf_retention": True,
        "external_score": "abs(sum_i H_ai*c_i) / max(abs(E_t-H_aa), 1e-12)",
        "current_score": "abs(c_i)",
        "randomness": "none",
        "ordered_determinants": [det_dict(det) for det in determinants],
    })


def write_artifacts(result: C4Result, archive_path: Path, manifest_path: Path) -> None:
    archive_path = archive_path.resolve(); manifest_path = manifest_path.resolve()
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(archive_path, **{CONTROL: np.asarray([det.to_sqd_convention(NORB) for det in result.determinants], dtype=np.uint8)})
    ordered_hash = ordered_determinant_hash(result.determinants)
    replay_energy, replay_residual = replay_variational_energy(result.determinants, *load_canonical_integrals())
    replay_disagreement = abs(float(result.energy) - replay_energy)
    if replay_disagreement > 1e-10 or replay_residual >= 1e-9:
        raise ValueError("independent C4 K=500 replay failed")
    payload = {
        "schema_version": 1, "status": "B7_C4_ASCI_CIPSI_SOURCE_READY", "control": CONTROL, "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256, "canonical_integrals_npz_sha256": EXPECTED_INTEGRALS_SHA256, "archive": archive_path.relative_to(ROOT).as_posix(), "archive_candidate": CONTROL,
        "archive_sha256": sha256_path(archive_path), "anchor_size": ANCHOR_SIZE, "target_size": TARGET_SIZE, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD,
        "initial_anchor_hash": ordered_hash, "source_proposal_hash": source_proposal_hash(result.determinants), "proposal_definition_hash": proposal_definition_hash(result.determinants), "determinants": [det_dict(det) for det in result.determinants],
        "algorithm": {"identity": "deterministic iterative multireference ASCI/CIPSI", "version": ALGORITHM_VERSION, "external_score": "abs(sum_i H_ai*c_i) / max(abs(E_t-H_aa), 1e-12)", "current_score": "abs(c_i)", "hf_always_retained": True, "tie_breaking": "score descending, alpha integer, beta integer", "max_iterations": MAX_ITERATIONS, "denominator_floor": DENOMINATOR_FLOOR, "randomness": "none"},
        "termination_status": result.termination_status, "scientific_review_required": result.termination_status == "iteration_cap", "iteration_history": result.records, "proposal_cost": result.proposal_cost, "final_anchor_energy_Eh": result.energy, "final_anchor_residual_norm": result.residual, "rank_summary": _rank_summary(result.determinants),
        "independent_replay": {"energy_Eh": replay_energy, "rayleigh_energy_Eh": replay_energy, "residual_norm": replay_residual, "generator_replay_disagreement_Eh": replay_disagreement, "method": "dense Slater-Condon matrix plus numpy.linalg.eigh"},
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0, "source_generation": "canonical Hamiltonian and HF only", "environment": {"python": platform.python_version(), "platform": platform.platform()},
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive-output", type=Path, required=True)
    parser.add_argument("--manifest-output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--execution-commit")
    args = parser.parse_args()
    h1e, eri, ecore = load_canonical_integrals()
    if not args.resume and ((args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output).exists() or (args.manifest_output if args.manifest_output.is_absolute() else ROOT / args.manifest_output).exists()):
        parser.error("refusing to overwrite an existing C4 source artifact")
    result = generate_c4(h1e, eri, ecore, workers=args.workers, checkpoint_path=(args.checkpoint.resolve() if args.checkpoint else None), resume=args.resume, execution_commit=args.execution_commit)
    if len(result.determinants) != ANCHOR_SIZE or result.determinants[0] != get_hf_determinant(*NELEC):
        raise RuntimeError("C4 final basis invariant failed")
    write_artifacts(result, args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output, args.manifest_output if args.manifest_output.is_absolute() else ROOT / args.manifest_output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
