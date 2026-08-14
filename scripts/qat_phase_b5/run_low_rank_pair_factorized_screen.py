"""Screen a low-rank factorized opposite-spin pair-excitation layer.

The prior pair-hopping diagnostic used a short list of individually selected
pair rotations.  This screen instead forms the complete occupied-to-virtual
pair-amplitude matrix from the canonical FCIDUMP/MP2 construction, compresses
it by a frozen rank-1 or rank-2 SVD, and applies the resulting all-pair
first-order Trotter layer inside the frozen Givens scaffold.  It is a
zero-HQC, Hamiltonian-only sampler diagnostic: no target determinants or
quantum samples are used to choose the layer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, load_fcidump
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB, apply_rotation, build_mp2_scores

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/low_rank_pair_factorized_screen.json"
OCCUPIED = tuple(range(15))
VIRTUAL = tuple(range(15, 20))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_base() -> tuple[list[list[int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return row["graph_edges"], row["parameters"]


def pair_amplitude_matrix(h1e: np.ndarray, eri: np.ndarray) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    records, _, _ = build_mp2_scores(h1e, eri)
    matrix = np.zeros((len(OCCUPIED), len(VIRTUAL)), dtype=float)
    generators = []
    for i in OCCUPIED:
        for a in VIRTUAL:
            row = next((item for item in records if tuple(item["generator"]) == (i, a, i, a)), None)
            if row is None:
                raise RuntimeError(f"missing canonical pair amplitude for {(i, a, i, a)}")
            matrix[i, a - VIRTUAL[0]] = float(row["mp2_amplitude"])
            generators.append((i, a, i, a))
    if not np.isfinite(matrix).all() or np.max(np.abs(matrix)) <= 0.0:
        raise RuntimeError("pair-amplitude matrix is invalid")
    return matrix, generators


def factorized_angles(matrix: np.ndarray, rank: int, scale: float) -> tuple[np.ndarray, dict]:
    if rank <= 0 or rank > min(matrix.shape):
        raise ValueError("factor rank is outside the matrix dimensions")
    left, singular, right = np.linalg.svd(matrix, full_matrices=False)
    approximation = left[:, :rank] @ np.diag(singular[:rank]) @ right[:rank, :]
    max_abs = float(np.max(np.abs(approximation)))
    if max_abs <= 0.0:
        raise RuntimeError("factorized pair approximation is zero")
    angles = float(scale) * approximation / max_abs
    return angles, {
        "matrix_shape": list(matrix.shape),
        "requested_rank": int(rank),
        "singular_values": [float(value) for value in singular],
        "frobenius_relative_error": float(np.linalg.norm(matrix - approximation) / np.linalg.norm(matrix)),
        "approximation_max_abs": max_abs,
        "angle_scale": float(scale),
        "angles_sha256": hashlib.sha256(np.asarray(angles, dtype=np.float64).tobytes()).hexdigest(),
    }


def sample_candidate(
    g_edges: list[list[int]],
    g_angles: list[float],
    generators: list[tuple[int, int, int, int]],
    angles: np.ndarray,
    givens_pairs: int,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta), max_states)
    schedule = []
    for generator, angle in zip(generators, angles.reshape(-1)):
        if abs(float(angle)) <= 1e-14:
            continue
        state = apply_rotation(state, generator, float(angle), max_states)
        schedule.append({"generator": list(generator), "angle": float(angle)})
    for edge, theta in reversed(list(zip(g_edges[:edge_count], g_angles[:edge_count]))):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected], dtype=bool)
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "givens_interactions": 2 * edge_count,
        "pair_generators_nonzero": len(schedule),
        "pair_schedule": schedule,
    }


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if not valid:
        return {"valid_shots": 0, "unique_valid_determinants": 0, "fixed_budget_variational": {}}
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {
        "valid_shots": len(valid),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid),
        "rank_counts_over_unique": {str(rank): sum(int(det.excitation_rank(hf) == rank) for det in ordering) for rank in range(5)},
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--pair-ranks", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.max_states <= 0:
        parser.error("shots, givens-pairs, and max-states must be positive")
    if any(rank <= 0 or rank > 5 for rank in args.pair_ranks) or any(scale <= 0 for scale in args.angle_scales):
        parser.error("pair ranks or angle scales are invalid")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    matrix, generators = pair_amplitude_matrix(h1e, eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for rank in args.pair_ranks:
        for scale in args.angle_scales:
            candidate_id = f"low_rank_pair_factorized_r{rank}_s{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "pair_rank": int(rank), "angle_scale": float(scale), "status": "COMPLETED"}
            try:
                angles, factor_meta = factorized_angles(matrix, rank, scale)
                samples, metrics = sample_candidate(g_edges, g_angles, generators, angles, args.givens_pairs, args.shots, 20261030 + ordinal, args.max_states)
                arrays[candidate_id] = samples
                row["factorization"] = factor_meta
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
            print(json.dumps({"candidate_id": candidate_id, "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}, indent=2))

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_LOW_RANK_FACTORIZED_PAIR_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "complete occupied-to-virtual opposite-spin pair matrix from canonical-FCIDUMP MP2 amplitudes, compressed by rank-1/rank-2 SVD; no public, DMRG, or measured support",
        "operator_definition": "first-order Trotter product of all nonzero opposite-spin pair rotations from a low-rank factorized amplitude matrix, wrapped by U_dagger_pair_layer_U",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "pair_ranks": [int(value) for value in args.pair_ranks],
        "angle_scales": [float(value) for value in args.angle_scales],
        "pair_matrix_shape": list(matrix.shape),
        "pair_matrix_sha256": hashlib.sha256(np.asarray(matrix, dtype=np.float64).tobytes()).hexdigest(),
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "givens_interactions": 4 * int(args.givens_pairs), "pair_generators_upper_bound": len(generators), "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
