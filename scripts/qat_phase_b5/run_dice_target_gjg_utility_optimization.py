"""Optimize a compact target-activity G-J-G state for fixed-K utility.

The architecture and edge selection are frozen by the companion target-
activity screen.  Only the eight selected second-layer Givens angles are
optimized, and the objective is the exact canonical fixed-K=100 variational
energy of the state's probability-ranked determinants.  Dice held-out rows
are never in the objective or recovery basis; they are an independent
transfer check after sampling.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_dice_guided_jastrow_overlap_screen import (
    BASE,
    FCIDUMP,
    GRAPH,
    SUPPORT,
    load_base,
    load_cross_spin_edges,
    load_support,
    sha256,
)
from scripts.qat_phase_b5.run_dice_target_gjg_screen import (
    HF,
    NELEC,
    NORB,
    analyze,
    state_from_target_gjg,
    target_activity_scores,
)
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_utility_optimization.json"


def state_with_angles(g_edges, g_angles, ranked_g2, j_edges, j_angles, g1_count, g2_count, angles, max_states):
    state = {(HF, HF): 1.0 + 0.0j}
    from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, apply_jastrow
    for edge, angle in zip(g_edges[:g1_count], g_angles[:g1_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    state = apply_jastrow(state, j_edges, j_angles)
    for row, angle in zip(ranked_g2[:g2_count], angles):
        edge = row["edge"]
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    return state


def top_k_energy(state, h1e, eri, ecore, k=100):
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    order = np.argsort(-probabilities, kind="stable")[: min(k, len(keys))]
    determinants = [Determinant(alpha=int(keys[index][0]), beta=int(keys[index][1])) for index in order]
    result = solve_exact_joint_subspace(determinants, h1e, eri, ecore, NELEC)
    return float(result.variational_energy), int(len(determinants)), float(result.residual_norm)


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--jastrow-count", type=int, default=8)
    parser.add_argument("--g1-count", type=int, default=16)
    parser.add_argument("--g2-count", type=int, default=8)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--maxiter", type=int, default=12)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.jastrow_count, args.g1_count, args.g2_count, args.shots, args.max_states, args.maxiter) <= 0:
        parser.error("counts, shots, max-states, and maxiter must be positive")

    support = load_support(SUPPORT)
    training_rows, heldout_rows = support[0::2], support[1::2]
    training = [{"alpha": int(row["alpha"]), "beta": int(row["beta"]), "coefficient": float(row["coefficient"])} for row in training_rows]
    heldout = {(int(row["alpha"]), int(row["beta"])): float(row["coefficient"]) for row in heldout_rows}
    g_edges, g_angles = load_base()
    ranked_g2 = target_activity_scores(training, g_edges)
    j_edges = load_cross_spin_edges(args.jastrow_count)
    j_angles = [0.40 * (-1.0 if index < min(6, args.jastrow_count) else 1.0) for index in range(args.jastrow_count)]
    h1e, eri, ecore = load_integrals()
    initial_angles = np.asarray([g_angles[int(row["pool_index"])] for row in ranked_g2[: args.g2_count]], dtype=float)
    started = time.perf_counter()
    evaluations = []

    def objective(values):
        state = state_with_angles(g_edges, g_angles, ranked_g2, j_edges, j_angles, args.g1_count, args.g2_count, values, args.max_states)
        energy, basis_size, residual = top_k_energy(state, h1e, eri, ecore, k=100)
        evaluations.append({"energy_Eh": energy, "basis_size": basis_size, "residual_norm": residual, "angles": [float(x) for x in values]})
        return energy

    initial_state = state_with_angles(g_edges, g_angles, ranked_g2, j_edges, j_angles, args.g1_count, args.g2_count, initial_angles, args.max_states)
    initial_energy, initial_basis_size, initial_residual = top_k_energy(initial_state, h1e, eri, ecore, k=100)
    optimized = minimize(
        objective,
        initial_angles,
        method="Powell",
        bounds=[(-1.5, 1.5)] * args.g2_count,
        options={"maxiter": int(args.maxiter), "xtol": 1e-3, "ftol": 1e-7, "disp": False},
    )
    optimized_angles = np.asarray(optimized.x, dtype=float)
    optimized_state = state_with_angles(g_edges, g_angles, ranked_g2, j_edges, j_angles, args.g1_count, args.g2_count, optimized_angles, args.max_states)
    optimized_energy, optimized_basis_size, optimized_residual = top_k_energy(optimized_state, h1e, eri, ecore, k=100)

    rng = np.random.default_rng(20261011)
    arrays = {}
    analyses = {}
    for label, state in (("initial", initial_state), ("optimized", optimized_state)):
        keys = list(state)
        probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
        probabilities /= probabilities.sum()
        indices = rng.choice(len(keys), size=args.shots, replace=True, p=probabilities)
        rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
        arrays[label] = rows
        analyses[label] = analyze(rows, h1e, eri, ecore, heldout)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_TARGET_GJG_UTILITY_OPTIMIZATION",
        "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": sha256(FCIDUMP),
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "support_source": str(SUPPORT.relative_to(ROOT)),
        "support_sha256": sha256(SUPPORT),
        "base_circuit_source": str(BASE.relative_to(ROOT)),
        "base_circuit_sha256": sha256(BASE),
        "graph_source": str(GRAPH.relative_to(ROOT)),
        "graph_sha256": sha256(GRAPH),
        "split": {"training_rows": len(training_rows), "heldout_rows": len(heldout_rows), "policy": "training selects the second-layer edge pool; heldout validates transfer only"},
        "selection_policy": "target-activity-selected G2=8 compact layer from the companion screen; no held-out or public determinant is appended",
        "optimization_policy": "Powell optimization of selected G2 angles against exact canonical top-K=100 probability-ranked variational subspace energy",
        "recovery_policy": "measured valid samples only; no Dice, DMRG, or public determinant is inserted into recovery",
        "jastrow_count": int(args.jastrow_count),
        "g1_count": int(args.g1_count),
        "g2_count": int(args.g2_count),
        "shots_per_candidate": int(args.shots),
        "max_states": int(args.max_states),
        "maxiter": int(args.maxiter),
        "selected_g2_edges": ranked_g2[: args.g2_count],
        "initial_angles": [float(x) for x in initial_angles],
        "optimized_angles": [float(x) for x in optimized_angles],
        "initial_fixed_k100": {"energy_Eh": initial_energy, "basis_size": initial_basis_size, "residual_norm": initial_residual},
        "optimized_fixed_k100": {"energy_Eh": optimized_energy, "basis_size": optimized_basis_size, "residual_norm": optimized_residual},
        "optimization": {"method": "Powell", "success": bool(optimized.success), "message": str(optimized.message), "iterations": int(getattr(optimized, "nit", -1)), "function_evaluations": int(getattr(optimized, "nfev", -1)), "evaluation_trace": evaluations},
        "results": analyses,
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": __import__("platform").platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "initial": {"energy": initial_energy, "unique": analyses["initial"]["unique_valid_determinants"], "heldout_hits": analyses["initial"]["heldout_unique_hits"]}, "optimized": {"energy": optimized_energy, "unique": analyses["optimized"]["unique_valid_determinants"], "heldout_hits": analyses["optimized"]["heldout_unique_hits"]}, "evaluations": len(evaluations), "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
