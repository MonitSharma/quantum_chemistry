"""Run a bounded local optimization of a Hamiltonian-ranked double sampler.

This is a zero-HQC local-gate diagnostic.  The circuit family is a sparse,
number-preserving product of mixed-spin double rotations, but its angles are
optimized against the canonical FCIDUMP energy before sampling.  No public or
DMRG determinant support is inserted into either the proposal or recovery
space.  The optimization is deliberately small and deterministic so that it
tests the protocol's local-optimization branch without opening an execution
gate.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
)
from scripts.qat_phase_b5.run_canonical_givens_double_sparse_screen import analyze

NORB = 20
NELEC = (15, 15)
FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_double_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_for_angles(generators: list[tuple[int, int, int, int]], angles: np.ndarray, max_states: int) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, float(angle), max_states)
    return state


def energy_for_angles(
    generators: list[tuple[int, int, int, int]],
    angles: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    max_states: int,
) -> tuple[float, dict[tuple[int, int], complex]]:
    state = state_for_angles(generators, angles, max_states)
    determinants = [Determinant(alpha=alpha, beta=beta) for alpha, beta in state]
    vector = np.asarray([state[(det.alpha, det.beta)].real for det in determinants], dtype=float)
    norm = float(np.linalg.norm(vector))
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("optimized sparse state has no finite norm")
    vector /= norm
    # The support is at most 2**generator_count for this bounded product.  A
    # direct support-restricted contraction avoids rebuilding all connected
    # Hamiltonian edges at every optimizer evaluation.
    energy = 0.0
    for index, left in enumerate(determinants):
        energy += vector[index] * vector[index] * _diagonal(left, NORB, h1e, eri, ecore)
        for other in range(index):
            coupling = joint_matrix_element(left, determinants[other], NORB, h1e, eri, ecore)
            energy += 2.0 * vector[index] * vector[other] * coupling
    return float(energy), state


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
    parser.add_argument("--max-states", type=int, default=500000)
    parser.add_argument("--max-iterations", type=int, default=40)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.generator_count <= 0 or args.max_states <= 0 or args.max_iterations <= 0:
        parser.error("shots, generator-count, max-states, and max-iterations must be positive")

    h1e, eri, ecore = load_fcidump(FCIDUMP)
    records, _, _ = build_mp2_scores(h1e, eri)
    selected = records[: int(args.generator_count)]
    generators = [tuple(int(value) for value in row["generator"]) for row in selected]
    max_score = float(selected[0]["score"])
    initial = np.asarray([float(args.angle_scale * row["mp2_amplitude"] / max_score) for row in selected], dtype=float)
    started = time.perf_counter()
    initial_energy, _ = energy_for_angles(generators, initial, h1e, eri, ecore, args.max_states)

    from scipy.optimize import minimize

    evaluations = 0

    def objective(angles: np.ndarray) -> float:
        nonlocal evaluations
        evaluations += 1
        value, _ = energy_for_angles(generators, np.asarray(angles, dtype=float), h1e, eri, ecore, args.max_states)
        return value

    result = minimize(
        objective,
        initial,
        method="Powell",
        bounds=[(-1.5, 1.5)] * len(initial),
        options={"maxiter": int(args.max_iterations), "maxfev": max(100, int(args.max_iterations) * len(initial) * 8), "xtol": 1e-4, "ftol": 1e-8},
    )
    optimized = np.asarray(result.x, dtype=float)
    final_energy, final_state = energy_for_angles(generators, optimized, h1e, eri, ecore, args.max_states)
    rows = sample_state(final_state, args.shots, 20260860)
    analysis = analyze(rows, h1e, eri, ecore)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, optimized=rows.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_LOCALLY_OPTIMIZED_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "selection_policy": "top canonical-FCIDUMP mixed-spin MP2 amplitudes; Hamiltonian only, no public or DMRG determinant support",
        "optimization_policy": "Powell optimization of the sparse product-rotation angles against the exact local FCIDUMP expectation value",
        "recovery_policy": "frequency-ranked measured support only; no external determinant padding",
        "generator_count": int(args.generator_count),
        "generators": [list(generator) for generator in generators],
        "initial_angles": initial.tolist(),
        "optimized_angles": optimized.tolist(),
        "initial_energy_Eh": float(initial_energy),
        "optimized_energy_Eh": float(final_energy),
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
        "optimizer_evaluations": int(evaluations),
        "state_count": int(len(final_state)),
        "state_norm": float(sum(abs(value) ** 2 for value in final_state.values())),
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
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "initial_energy_Eh": payload["initial_energy_Eh"],
        "optimized_energy_Eh": payload["optimized_energy_Eh"],
        "unique": analysis["unique_valid_determinants"],
        "K100": analysis["fixed_budget_variational"].get("100"),
        "K500": analysis["fixed_budget_variational"].get("500"),
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
