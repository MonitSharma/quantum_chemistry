"""Screen a locally optimized, spin-balanced singles-plus-doubles sampler.

This is a zero-HQC local-gate diagnostic.  A small Hamiltonian-ranked set of
spatial orbital rotations is paired across alpha/beta spin, followed by a
small set of mixed-spin double rotations.  All angles are optimized against
the exact local FCIDUMP expectation value before sampling.  The proposal and
recovery spaces contain only measured support; no public or DMRG determinants
are inserted.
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
from scripts.qat_phase_b5.run_canonical_givens_double_sparse_screen import analyze
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    apply_action,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
)

NORB = 20
NOCC = 15
NELEC = (15, 15)
FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/locally_optimized_singles_doubles_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_body_pair(alpha: int, beta: int, spin: int, hole: int, particle: int) -> tuple[int, int, int] | None:
    return apply_action(alpha, beta, [(spin, False, hole), (spin, True, particle)])


def reverse_one_body_pair(alpha: int, beta: int, spin: int, hole: int, particle: int) -> tuple[int, int, int] | None:
    return apply_action(alpha, beta, [(spin, False, particle), (spin, True, hole)])


def apply_single_rotation(
    state: dict[tuple[int, int], complex],
    pair: tuple[int, int],
    theta: float,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    hole, particle = pair
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        for spin in (0, 1):
            alpha, beta = determinant
            forward = one_body_pair(alpha, beta, spin, hole, particle)
            if forward is not None:
                partner = (forward[0], forward[1])
                key = tuple(sorted((determinant, partner)))
                pairs[key] = (determinant, partner, forward[2])
            reverse = reverse_one_body_pair(alpha, beta, spin, hole, particle)
            if reverse is not None:
                source = (reverse[0], reverse[1])
                key = tuple(sorted((source, determinant)))
                pairs[key] = (source, determinant, reverse[2])
    cosine = float(np.cos(theta))
    sine = float(np.sin(theta))
    updated = dict(state)
    for source, target, sign in pairs.values():
        source_value = state.get(source, 0.0 + 0.0j)
        target_value = state.get(target, 0.0 + 0.0j)
        updated[source] = cosine * source_value - sign * sine * target_value
        updated[target] = sign * sine * source_value + cosine * target_value
    if len(updated) > max_states:
        raise RuntimeError(f"sparse state exceeded max_states={max_states} ({len(updated)})")
    return {key: value for key, value in updated.items() if abs(value) > 1e-14}


def state_for_angles(
    singles: list[tuple[int, int]],
    doubles: list[tuple[int, int, int, int]],
    angles: np.ndarray,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    single_count = len(singles)
    for pair, angle in zip(singles, angles[:single_count]):
        state = apply_single_rotation(state, pair, float(angle), max_states)
    for generator, angle in zip(doubles, angles[single_count:]):
        state = apply_rotation(state, generator, float(angle), max_states)
    return state


def energy_for_angles(
    singles: list[tuple[int, int]],
    doubles: list[tuple[int, int, int, int]],
    angles: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    max_states: int,
) -> tuple[float, dict[tuple[int, int], complex]]:
    state = state_for_angles(singles, doubles, angles, max_states)
    determinants = [Determinant(alpha=alpha, beta=beta) for alpha, beta in state]
    vector = np.asarray([state[(det.alpha, det.beta)].real for det in determinants], dtype=float)
    norm = float(np.linalg.norm(vector))
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("optimized sparse state has no finite norm")
    vector /= norm
    energy = 0.0
    for index, left in enumerate(determinants):
        energy += vector[index] * vector[index] * _diagonal(left, NORB, h1e, eri, ecore)
        for other in range(index):
            energy += 2.0 * vector[index] * vector[other] * joint_matrix_element(
                left, determinants[other], NORB, h1e, eri, ecore
            )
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
    parser.add_argument("--single-count", type=int, default=4)
    parser.add_argument("--double-count", type=int, default=4)
    parser.add_argument("--single-scale", type=float, default=0.15)
    parser.add_argument("--double-scale", type=float, default=0.30)
    parser.add_argument("--max-states", type=int, default=500000)
    parser.add_argument("--max-iterations", type=int, default=20)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.single_count <= 0 or args.double_count <= 0 or args.max_states <= 0 or args.max_iterations <= 0:
        parser.error("shots, counts, max-states, and max-iterations must be positive")

    h1e, eri, ecore = load_fcidump(FCIDUMP)
    records, _, fock = build_mp2_scores(h1e, eri)
    singles_ranked = [
        (abs(float(fock[i, a])), (int(i), int(a)))
        for i in range(NOCC)
        for a in range(NOCC, NORB)
    ]
    singles_ranked.sort(key=lambda item: (-item[0], item[1]))
    singles = [pair for _, pair in singles_ranked[: int(args.single_count)]]
    doubles = [tuple(int(value) for value in row["generator"]) for row in records[: int(args.double_count)]]
    max_single = max(score for score, _ in singles_ranked)
    max_double = float(records[0]["score"])
    initial = np.asarray(
        [float(args.single_scale * next(score for score, pair in singles_ranked if pair == pair0) / max_single) for pair0 in singles]
        + [float(args.double_scale * row["mp2_amplitude"] / max_double) for row in records[: int(args.double_count)]],
        dtype=float,
    )
    started = time.perf_counter()
    initial_energy, _ = energy_for_angles(singles, doubles, initial, h1e, eri, ecore, args.max_states)

    from scipy.optimize import minimize

    evaluations = 0

    def objective(angles: np.ndarray) -> float:
        nonlocal evaluations
        evaluations += 1
        value, _ = energy_for_angles(singles, doubles, np.asarray(angles, dtype=float), h1e, eri, ecore, args.max_states)
        return value

    result = minimize(
        objective,
        initial,
        method="Powell",
        bounds=[(-1.5, 1.5)] * len(initial),
        options={"maxiter": int(args.max_iterations), "maxfev": max(100, int(args.max_iterations) * len(initial) * 8), "xtol": 1e-4, "ftol": 1e-8},
    )
    optimized = np.asarray(result.x, dtype=float)
    final_energy, final_state = energy_for_angles(singles, doubles, optimized, h1e, eri, ecore, args.max_states)
    rows = sample_state(final_state, args.shots, 20260861)
    analysis = analyze(rows, h1e, eri, ecore)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, optimized=rows.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_LOCALLY_OPTIMIZED_SINGLES_DOUBLES_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "selection_policy": "top canonical-FCIDUMP off-diagonal Fock spatial pairs and mixed-spin MP2 amplitudes; no public or DMRG determinant support",
        "spin_policy": "each selected single orbital rotation is applied identically to alpha and beta sectors",
        "optimization_policy": "Powell optimization of all singles-plus-doubles angles against the exact local FCIDUMP expectation value",
        "recovery_policy": "frequency-ranked measured support only; no external determinant padding",
        "single_generators": [list(pair) for pair in singles],
        "double_generators": [list(generator) for generator in doubles],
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
