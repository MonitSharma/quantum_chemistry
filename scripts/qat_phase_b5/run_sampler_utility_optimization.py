"""Optimize a sparse double sampler for fixed-budget support utility.

This is a zero-HQC local-gate diagnostic.  Unlike the preceding angle
optimization, the objective is the exact K=100 subspace energy of the highest-
probability determinants, with an explicit penalty when the support has fewer
than K determinants.  The sampler still uses only canonical-FCIDUMP-ranked
mixed-spin generators; no target, DMRG, or public determinant support is
inserted.  The final state is sampled and passed through the ordinary frozen
frequency/first-seen analysis.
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
from chemistry.budget_sqd.dynamic_sci import _diagonal, joint_matrix_element
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_canonical_givens_double_sparse_screen import analyze
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
)

NORB = 20
NELEC = (15, 15)
K_OBJECTIVE = 100
FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/sampler_utility_optimization.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diverse_records(records: list[dict], count: int) -> list[dict]:
    chosen: list[dict] = []
    seen: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    for row in records:
        i, a, j, b = (int(value) for value in row["generator"])
        key = tuple(sorted(((i, a), (j, b))))
        if key in seen:
            continue
        seen.add(key)
        chosen.append(row)
        if len(chosen) == count:
            break
    if len(chosen) != count:
        raise ValueError(f"only {len(chosen)} unique double generators available for count={count}")
    return chosen


def state_for_angles(generators: list[tuple[int, int, int, int]], angles: np.ndarray, max_states: int) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, float(angle), max_states)
    return state


def support_order(state: dict[tuple[int, int], complex]) -> list[Determinant]:
    return [
        Determinant(alpha=key[0], beta=key[1])
        for key in sorted(state, key=lambda item: (-abs(state[item]) ** 2, item[0], item[1]))
    ]


def ansatz_energy(state: dict[tuple[int, int], complex], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> float:
    dets = [Determinant(alpha=alpha, beta=beta) for alpha, beta in state]
    vector = np.asarray([state[(det.alpha, det.beta)].real for det in dets], dtype=float)
    vector /= float(np.linalg.norm(vector))
    energy = 0.0
    for index, left in enumerate(dets):
        energy += vector[index] * vector[index] * _diagonal(left, NORB, h1e, eri, ecore)
        for other in range(index):
            energy += 2.0 * vector[index] * vector[other] * joint_matrix_element(
                left, dets[other], NORB, h1e, eri, ecore
            )
    return float(energy)


def utility(
    generators: list[tuple[int, int, int, int]],
    angles: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    max_states: int,
) -> tuple[float, dict, dict[tuple[int, int], complex]]:
    state = state_for_angles(generators, angles, max_states)
    ordered = support_order(state)
    count = len(ordered)
    if count < K_OBJECTIVE:
        # The scale is intentionally large compared with mHa-level energy
        # changes: utility optimization must first create enough support.
        value = 0.05 * (K_OBJECTIVE - count) + 10.0
        return float(value), {"support_count": count, "objective_status": "support_shortfall"}, state
    top = ordered[:K_OBJECTIVE]
    result = solve_exact_joint_subspace(top, h1e, eri, ecore, NELEC)
    return float(result.variational_energy), {
        "support_count": count,
        "objective_status": "COMPLETED",
        "objective_K": K_OBJECTIVE,
        "objective_energy_Eh": float(result.variational_energy),
        "objective_residual_norm": float(result.residual_norm),
    }, state


def sample_state(state: dict[tuple[int, int], complex], shots: int, seed: int) -> np.ndarray:
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    probabilities /= float(probabilities.sum())
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    return np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices],
        dtype=bool,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-count", type=int, default=8)
    parser.add_argument("--angle-scale", type=float, default=0.30)
    parser.add_argument("--restarts", type=int, default=3)
    parser.add_argument("--max-iterations", type=int, default=12)
    parser.add_argument("--max-states", type=int, default=500000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.generator_count <= 0 or args.restarts <= 0 or args.max_iterations <= 0 or args.max_states <= 0:
        parser.error("shots, generator-count, restarts, max-iterations, and max-states must be positive")

    h1e, eri, ecore = load_fcidump(FCIDUMP)
    records, _, _ = build_mp2_scores(h1e, eri)
    selected = diverse_records(records, args.generator_count)
    generators = [tuple(int(value) for value in row["generator"]) for row in selected]
    max_score = float(max(row["score"] for row in selected))
    base = np.asarray([float(args.angle_scale * row["mp2_amplitude"] / max_score) for row in selected], dtype=float)
    started = time.perf_counter()
    evaluations = 0
    candidates = []
    rng = np.random.default_rng(20260862)

    for restart in range(args.restarts):
        initial = base.copy() if restart == 0 else rng.uniform(-0.8, 0.8, size=len(base))
        initial_value, initial_meta, _ = utility(generators, initial, h1e, eri, ecore, args.max_states)

        def objective(angles: np.ndarray) -> float:
            nonlocal evaluations
            evaluations += 1
            value, _, _ = utility(generators, np.asarray(angles, dtype=float), h1e, eri, ecore, args.max_states)
            return value

        from scipy.optimize import minimize

        result = minimize(
            objective,
            initial,
            method="Powell",
            bounds=[(-1.4, 1.4)] * len(initial),
            options={"maxiter": int(args.max_iterations), "maxfev": max(120, int(args.max_iterations) * len(initial) * 10), "xtol": 1e-4, "ftol": 1e-8},
        )
        value, metadata, state = utility(generators, np.asarray(result.x, dtype=float), h1e, eri, ecore, args.max_states)
        candidates.append({
            "restart": int(restart),
            "initial_angles": initial.tolist(),
            "initial_objective": float(initial_value),
            "initial_metadata": initial_meta,
            "optimized_angles": np.asarray(result.x, dtype=float).tolist(),
            "optimized_objective": float(value),
            "optimized_metadata": metadata,
            "optimizer_success": bool(result.success),
            "optimizer_message": str(result.message),
            "state_count": int(len(state)),
        })

    best_index = min(range(len(candidates)), key=lambda index: candidates[index]["optimized_objective"])
    best = candidates[best_index]
    final_state = state_for_angles(generators, np.asarray(best["optimized_angles"], dtype=float), args.max_states)
    rows = sample_state(final_state, args.shots, 20260863)
    analysis = analyze(rows, h1e, eri, ecore)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, optimized=rows.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_SAMPLER_UTILITY_OPTIMIZATION",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "selection_policy": "diverse canonical-FCIDUMP mixed-spin MP2 generator identities; no public or DMRG determinant support",
        "optimization_policy": "Powell multi-start optimization of exact highest-probability K=100 subspace energy with a support-shortfall penalty",
        "recovery_policy": "frequency-ranked measured support only; no external determinant padding",
        "generator_count": int(args.generator_count),
        "generators": [list(generator) for generator in generators],
        "objective_K": K_OBJECTIVE,
        "restarts": int(args.restarts),
        "candidates": candidates,
        "selected_restart": int(best["restart"]),
        "selected_objective_Eh": float(best["optimized_objective"]),
        "selected_state_count": int(len(final_state)),
        "shots": int(args.shots),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "analysis": analysis,
        "backend": "exact sparse fixed-sector determinant rotation",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started,
        "optimizer_evaluations": int(evaluations),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "selected_restart": payload["selected_restart"],
        "selected_objective_Eh": payload["selected_objective_Eh"],
        "state_count": payload["selected_state_count"],
        "unique": analysis["unique_valid_determinants"],
        "K100": analysis["fixed_budget_variational"].get("100"),
        "K500": analysis["fixed_budget_variational"].get("500"),
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
