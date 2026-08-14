"""Optimize outer layer amplitudes of the held-out training-path sampler.

The generator schedule is frozen after training-half co-occurrence selection;
only one scalar angle per repeated path layer is optimized. The objective is
the exact variational energy in the highest-probability measured-state proxy
at K=500, with a support-shortfall penalty. Held-out support is reported only
after optimization and is never used in the objective.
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

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NORB, apply_rotation, load_fcidump
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze, apply_same_spin_rotation
from scripts.qat_phase_b5.run_training_path_excitation_screen import build_schedule, heldout_hits, load_support

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/training_path_utility_optimization.json"
OBJECTIVE_K = 500


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_for_scales(schedule, scales: np.ndarray, max_states: int) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for scale in scales:
        for layer in schedule:
            for kind, generator, weight in layer:
                angle = float(scale * weight)
                if kind == "mixed":
                    state = apply_rotation(state, generator, angle, max_states)
                else:
                    state = apply_same_spin_rotation(state, int(kind), generator, angle, max_states)
    return state


def top_determinants(state: dict[tuple[int, int], complex], count: int) -> list[Determinant]:
    return [Determinant(alpha=key[0], beta=key[1]) for key in sorted(state, key=lambda item: (-abs(state[item]) ** 2, item[0], item[1]))[:count]]


def utility(scales: np.ndarray, schedule, h1e, eri, ecore, max_states: int) -> tuple[float, dict, dict[tuple[int, int], complex]]:
    state = state_for_scales(schedule, np.asarray(scales, dtype=float), max_states)
    if len(state) < OBJECTIVE_K:
        return 10.0 + 0.05 * (OBJECTIVE_K - len(state)), {"support_count": len(state), "status": "support_shortfall"}, state
    top = top_determinants(state, OBJECTIVE_K)
    result = solve_exact_joint_subspace(top, h1e, eri, ecore, (15, 15))
    return float(result.variational_energy), {"support_count": len(state), "objective_K": OBJECTIVE_K, "objective_energy_Eh": float(result.variational_energy), "objective_residual_norm": float(result.residual_norm)}, state


def sample_state(state: dict[tuple[int, int], complex], shots: int, seed: int) -> np.ndarray:
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= float(probabilities.sum())
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    return np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=10000)
    parser.add_argument("--generator-count", type=int, default=64)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--initial-scale", type=float, default=0.15)
    parser.add_argument("--restarts", type=int, default=2)
    parser.add_argument("--max-iterations", type=int, default=10)
    parser.add_argument("--max-states", type=int, default=500000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.generator_count <= 0 or args.layers <= 0 or args.restarts <= 0 or args.max_iterations <= 0 or args.max_states <= 0 or args.initial_scale <= 0:
        parser.error("all counts, scales, and bounds must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    training, heldout = support_rows[: len(support_rows) // 2], support_rows[len(support_rows) // 2 :]
    schedule, schedule_meta = build_schedule(training, args.generator_count)
    initial = np.full(args.layers, float(args.initial_scale), dtype=float)
    rng = np.random.default_rng(20260829)
    evaluations = 0
    candidates = []
    started = time.perf_counter()
    from scipy.optimize import minimize

    for restart in range(args.restarts):
        x0 = initial.copy() if restart == 0 else rng.uniform(0.03, 0.45, size=args.layers)

        def objective(x: np.ndarray) -> float:
            nonlocal evaluations
            evaluations += 1
            value, _, _ = utility(x, schedule, h1e, eri, ecore, args.max_states)
            return value

        result = minimize(objective, x0, method="Powell", bounds=[(0.01, 0.8)] * args.layers, options={"maxiter": int(args.max_iterations), "maxfev": max(80, args.max_iterations * args.layers * 12), "xtol": 1e-4, "ftol": 1e-8})
        value, metadata, state = utility(np.asarray(result.x, dtype=float), schedule, h1e, eri, ecore, args.max_states)
        candidates.append({"restart": restart, "initial_scales": x0.tolist(), "optimized_scales": np.asarray(result.x, dtype=float).tolist(), "optimized_objective": float(value), "optimized_metadata": metadata, "optimizer_success": bool(result.success), "optimizer_message": str(result.message), "state_count": len(state)})
    best = min(candidates, key=lambda row: row["optimized_objective"])
    final_state = state_for_scales(schedule, np.asarray(best["optimized_scales"], dtype=float), args.max_states)
    rows = sample_state(final_state, args.shots, 20260830)
    analysis = analyze(rows, h1e, eri, ecore)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, optimized=rows.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_TRAINING_PATH_UTILITY_OPTIMIZATION",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "training only for schedule and objective; heldout validation after optimization"},
        "selection_policy": "frozen training-half co-occurrence excitation path",
        "optimization_policy": "Powell multi-start optimization of exact highest-probability K=500 subspace energy using one scalar per path layer",
        "recovery_policy": "frequency-ranked measured support only",
        "objective_K": OBJECTIVE_K,
        "layers": int(args.layers),
        "generator_count": int(args.generator_count),
        "initial_scale": float(args.initial_scale),
        "candidates": candidates,
        "selected_restart": int(best["restart"]),
        "selected_scales": best["optimized_scales"],
        "selected_objective_Eh": float(best["optimized_objective"]),
        "selected_state_count": len(final_state),
        "shots": int(args.shots),
        "heldout_validation": heldout_hits(rows, heldout),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "schedule": schedule_meta,
        "analysis": analysis,
        "backend": "exact sparse fixed-sector determinant rotation",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started,
        "optimizer_evaluations": evaluations,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "selected_scales": payload["selected_scales"], "objective": payload["selected_objective_Eh"], "unique": analysis["unique_valid_determinants"], "heldout": payload["heldout_validation"], "K500": analysis["fixed_budget_variational"].get("500"), "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
