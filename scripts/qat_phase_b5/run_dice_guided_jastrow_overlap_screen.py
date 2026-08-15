"""Fit sparse cross-spin Jastrow angles to a held-out Dice target split.

This is a zero-HQC design diagnostic.  The alternating ranked Dice split is
used only to fit Jastrow phases on the training rows and to measure transfer
on held-out rows.  The measured samples from the optimized state, rather
than Dice determinants, are the only inputs to fixed-budget recovery.

The circuit is the sparse number-preserving G-J-G form used by the local
correlated-sampler implementation: a leading frozen Givens layer, diagonal
density-density phases, and a second frozen Givens layer.  Cross-spin edges
are taken from the held-out-stable correlation graph and are frozen before
optimization.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import (
    HF,
    NORB,
    apply_givens,
    apply_jastrow,
)
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/expanded_dmrg_spin_graph.json"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict[str, float | int]]:
    rows: list[dict[str, float | int]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    "alpha": bits_to_int(row["alpha_bits"]),
                    "beta": bits_to_int(row["beta_bits"]),
                    "coefficient": float(row["coefficient"]),
                    "absolute_coefficient": float(row["absolute_coefficient"]),
                }
            )
    if not rows:
        raise ValueError("Dice support is empty")
    return rows


def load_base() -> tuple[list[tuple[int, int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return [tuple(int(x) for x in edge) for edge in row["graph_edges"]], [float(x) for x in row["parameters"]]


def load_cross_spin_edges(count: int) -> list[list[int]]:
    payload = json.loads(GRAPH.read_text(encoding="utf-8"))
    rows = payload["held_out_edge_stability"]["cross_spin"][str(count)]
    return [[int(row["left"]), int(row["right"])] for row in rows]


def state_from_jastrow(
    jastrow_angles: np.ndarray,
    g_edges: list[tuple[int, int]],
    g_angles: list[float],
    j_edges: list[list[int]],
    givens_count: int,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    leading_edges = g_edges[:givens_count]
    leading_angles = g_angles[:givens_count]
    for edge, angle in zip(leading_edges, leading_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    state = apply_jastrow(state, j_edges, [float(value) for value in jastrow_angles])
    for edge, angle in zip(leading_edges, leading_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    return state


def target_map(rows: list[dict[str, float | int]]) -> dict[tuple[int, int], float]:
    return {(int(row["alpha"]), int(row["beta"])): float(row["coefficient"]) for row in rows}


def overlap_objective(
    angles: np.ndarray,
    training: dict[tuple[int, int], float],
    target_norm_sq: float,
    g_edges: list[tuple[int, int]],
    g_angles: list[float],
    j_edges: list[list[int]],
    givens_count: int,
    max_states: int,
) -> float:
    try:
        state = state_from_jastrow(angles, g_edges, g_angles, j_edges, givens_count, max_states)
    except RuntimeError:
        return 1.0
    overlap = sum(value * state.get(key, 0.0j) for key, value in training.items())
    return float(1.0 - (abs(overlap) ** 2 / target_norm_sq)) if target_norm_sq > 0.0 else 1.0


def sample_state(state: dict[tuple[int, int], complex], shots: int, seed: int) -> np.ndarray:
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("invalid optimized-state norm")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    return np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices],
        dtype=bool,
    )


def analyze_samples(rows: np.ndarray, h1e, eri, ecore, heldout: dict[tuple[int, int], float]) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in np.asarray(rows, dtype=bool)]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if valid:
        canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
        ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    else:
        ordering, ranking = [], {}
    hf = get_hf_determinant(*NELEC)
    observed = {(det.alpha, det.beta) for det in valid}
    heldout_hits = observed & set(heldout)
    fixed: dict[str, dict] = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {
                "energy_Eh": float(result.variational_energy),
                "residual_norm": float(result.residual_norm),
                "converged": bool(result.converged),
            }
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "invalid_shots": int(len(rows) - len(valid)),
        "particle_valid_rate": float(len(valid) / len(rows)) if len(rows) else 0.0,
        "unique_valid_determinants": int(len(ordering)),
        "mixed_spin_valid_shots": int(sum(det.alpha != hf.alpha and det.beta != hf.beta for det in valid)),
        "heldout_unique_hits": int(len(heldout_hits)),
        "heldout_weight_captured": float(sum(heldout[key] ** 2 for key in heldout_hits)),
        "fixed_budget_variational": fixed,
        "ranking": ranking,
    }


def resource_metrics(givens_count: int, edge_count: int) -> dict[str, int | str]:
    return {
        "logical_qubits": 40,
        "g1_givens_interactions": int(givens_count),
        "g2_givens_interactions": int(givens_count),
        "jastrow_phase_interactions": int(edge_count),
        "cross_spin_jastrow_interactions": int(edge_count),
        "same_spin_jastrow_interactions": 0,
        "logical_two_qubit_interactions": int(2 * givens_count + edge_count),
        "native_givens_interaction_proxy": int(2 * givens_count),
        "native_zzphase_interaction_proxy": int(edge_count),
        "cost_status": "logical_native_proxy_only; provider compilation not performed",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edge-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--givens-count", type=int, default=16, help="leading generation-2 Givens interactions")
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--maxiter", type=int, default=30)
    parser.add_argument("--angle-bound", type=float, default=2.0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.edge_counts + [args.givens_count, args.shots, args.max_states, args.maxiter]) <= 0:
        parser.error("counts, shots, max-states, and maxiter must be positive")
    if args.givens_count > 38:
        parser.error("givens-count exceeds the frozen generation-2 scaffold")

    support = load_support(SUPPORT)
    training_rows, heldout_rows = support[0::2], support[1::2]
    training = target_map(training_rows)
    heldout = target_map(heldout_rows)
    target_norm_sq = float(sum(value * value for value in training.values()))
    g_edges, g_angles = load_base()
    h1e, eri, ecore = load_integrals()
    results: list[dict] = []
    arrays: dict[str, np.ndarray] = {}
    started_all = time.perf_counter()
    ordinal = 0
    for edge_count in args.edge_counts:
        j_edges = load_cross_spin_edges(int(edge_count))
        initial = np.asarray([0.40 * (-1.0 if index < 6 else 1.0) for index in range(edge_count)], dtype=float)
        for label, start in (("initial", initial), ("optimized", initial)):
            candidate_id = f"dice_guided_gjg_J{edge_count}_G{args.givens_count}_{label}"
            started = time.perf_counter()
            objective = lambda values: overlap_objective(
                values,
                training,
                target_norm_sq,
                g_edges,
                g_angles,
                j_edges,
                args.givens_count,
                args.max_states,
            )
            if label == "optimized":
                optimized = minimize(
                    objective,
                    start,
                    method="Powell",
                    bounds=[(-args.angle_bound, args.angle_bound)] * edge_count,
                    options={"maxiter": int(args.maxiter), "xtol": 1e-3, "ftol": 1e-5, "disp": False},
                )
                angles = np.asarray(optimized.x, dtype=float)
                optimization = {
                    "method": "Powell",
                    "success": bool(optimized.success),
                    "message": str(optimized.message),
                    "iterations": int(getattr(optimized, "nit", -1)),
                    "function_evaluations": int(getattr(optimized, "nfev", -1)),
                    "initial_objective": float(objective(start)),
                    "final_objective": float(optimized.fun),
                    "angles": [float(value) for value in angles],
                }
            else:
                angles = start
                optimization = {"method": "fixed_initialization", "initial_objective": float(objective(start)), "angles": [float(value) for value in angles]}
            try:
                state = state_from_jastrow(angles, g_edges, g_angles, j_edges, args.givens_count, args.max_states)
                rows = sample_state(state, args.shots, 20260819 + ordinal)
                arrays[candidate_id] = rows
                probabilities = np.asarray([abs(value) ** 2 for value in state.values()], dtype=float)
                result = {
                    "candidate_id": candidate_id,
                    "edge_count": int(edge_count),
                    "givens_count": int(args.givens_count),
                    "jastrow_edges": j_edges,
                    "jastrow_angles": [float(value) for value in angles],
                    "resource_metrics": resource_metrics(args.givens_count, edge_count),
                    "optimization": optimization,
                    "state_metrics": {"state_count": int(len(state)), "state_norm": float(probabilities.sum()), "max_probability": float(probabilities.max())},
                    "analysis": analyze_samples(rows, h1e, eri, ecore, heldout),
                    "status": "COMPLETED",
                    "wall_time_s": float(time.perf_counter() - started),
                }
            except Exception as exc:
                result = {
                    "candidate_id": candidate_id,
                    "edge_count": int(edge_count),
                    "givens_count": int(args.givens_count),
                    "optimization": optimization,
                    "status": "RUNTIME_OR_STATE_LIMIT",
                    "error": f"{type(exc).__name__}: {exc}",
                    "wall_time_s": float(time.perf_counter() - started),
                }
            results.append(result)
            ordinal += 1

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_GUIDED_JASTROW_OVERLAP_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(SUPPORT.relative_to(ROOT)),
        "support_sha256": sha256(SUPPORT),
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "canonical_fcidump_sha256": sha256(FCIDUMP),
        "split": {"training_rows": len(training_rows), "heldout_rows": len(heldout_rows), "policy": "alternating ranked Dice rows; training fits Jastrow angles and heldout measures transfer"},
        "givens_count": int(args.givens_count),
        "edge_counts": [int(value) for value in args.edge_counts],
        "shots_per_candidate": int(args.shots),
        "max_states": int(args.max_states),
        "maxiter": int(args.maxiter),
        "angle_bound": float(args.angle_bound),
        "ordering": "G-J-G",
        "selection_policy": "held-out-stable DMRG cross-spin graph edges frozen before fitting; Dice training coefficients fit only Jastrow phases",
        "recovery_policy": "measured valid samples only; no Dice, DMRG, or public determinant is inserted into recovery",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started_all),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "objective": row.get("optimization", {}).get("final_objective"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout_hits": row.get("analysis", {}).get("heldout_unique_hits"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
