"""Screen a spin-complete canonical double-excitation sampler locally.

The circuit contains same-spin alpha-alpha and beta-beta doubles as well as
mixed-spin alpha-beta doubles. All generators and signed amplitudes come from
the frozen canonical FCIDUMP; no target-support determinant is appended.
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
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_action,
    build_mp2_scores,
    load_fcidump,
)

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/spin_complete_double_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def same_forward(alpha: int, beta: int, spin: int, generator: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b = generator
    return apply_action(alpha, beta, [(spin, False, i), (spin, False, j), (spin, True, b), (spin, True, a)])


def same_reverse(alpha: int, beta: int, spin: int, generator: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b = generator
    return apply_action(alpha, beta, [(spin, False, a), (spin, False, b), (spin, True, j), (spin, True, i)])


def apply_same_spin_rotation(state: dict[tuple[int, int], complex], spin: int, generator: tuple[int, int, int, int], theta: float, max_states: int) -> dict[tuple[int, int], complex]:
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = same_forward(alpha, beta, spin, generator)
        if forward is not None:
            partner = (forward[0], forward[1])
            pairs[tuple(sorted((determinant, partner)))] = (determinant, partner, forward[2])
        reverse = same_reverse(alpha, beta, spin, generator)
        if reverse is not None:
            source = (reverse[0], reverse[1])
            pairs[tuple(sorted((source, determinant)))] = (source, determinant, reverse[2])
    cosine, sine = float(np.cos(theta)), float(np.sin(theta))
    updated = dict(state)
    for source, target, sign in pairs.values():
        source_value, target_value = state.get(source, 0.0j), state.get(target, 0.0j)
        updated[source] = cosine * source_value - sign * sine * target_value
        updated[target] = sign * sine * source_value + cosine * target_value
    if len(updated) > max_states:
        raise RuntimeError(f"sparse state exceeded max_states={max_states} ({len(updated)})")
    return {key: value for key, value in updated.items() if abs(value) > 1e-14}


def apply_mixed_spin_rotation(state, generator, theta, max_states):
    from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import apply_rotation
    return apply_rotation(state, generator, theta, max_states)


def build_same_scores(eri: np.ndarray, eps: np.ndarray) -> list[dict]:
    records = []
    for i in range(15):
        for j in range(i + 1, 15):
            for a in range(15, NORB):
                for b in range(a + 1, NORB):
                    denominator = float(eps[i] + eps[j] - eps[a] - eps[b])
                    if abs(denominator) < 1e-10:
                        continue
                    coupling = float(eri[i, a, j, b] - eri[i, b, j, a])
                    amplitude = coupling / denominator
                    if abs(amplitude) > 1e-14:
                        records.append({"generator": [i, j, a, b], "amplitude": amplitude, "score": abs(amplitude)})
    records.sort(key=lambda row: (-row["score"], row["generator"]))
    return records


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
    for k in (100, 500):
        if len(ordering) >= k:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
        else:
            fixed[str(k)] = {"status": "support_shortfall"}
    hf = Determinant(HF, HF)
    return {
        "valid_shots": len(valid),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": sum(int(det.alpha != HF and det.beta != HF) for det in valid),
        "same_spin_only_valid_shots": sum(int((det.alpha != HF) ^ (det.beta != HF)) for det in valid),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def sample(mixed, same, angle_scale, shots, seed, max_states):
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    max_mixed = max((abs(row["mp2_amplitude"]) for row in mixed), default=1.0)
    max_same = max((abs(row["amplitude"]) for row in same), default=1.0)
    schedule = []
    for row in mixed:
        schedule.append(("mixed", tuple(row["generator"]), float(angle_scale * row["mp2_amplitude"] / max_mixed)))
    for spin in (0, 1):
        for row in same:
            schedule.append((spin, tuple(row["generator"]), float(angle_scale * row["amplitude"] / max_same)))
    for kind, generator, angle in schedule:
        if kind == "mixed":
            state = apply_mixed_spin_rotation(state, generator, angle, max_states)
        else:
            state = apply_same_spin_rotation(state, int(kind), generator, angle, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "schedule_gate_count": len(schedule)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--mixed-count", type=int, default=32)
    parser.add_argument("--same-count", type=int, default=16)
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.mixed_count <= 0 or args.same_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.angle_scales):
        parser.error("shots, counts, angles, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    mixed_records, eps, _ = build_mp2_scores(h1e, eri)
    same_records = build_same_scores(eri, eps)
    mixed = mixed_records[: args.mixed_count]
    same = same_records[: args.same_count]
    results, arrays = [], {}
    started_all = time.perf_counter()
    for index, angle_scale in enumerate(args.angle_scales):
        candidate_id = f"spin_complete_double_M{args.mixed_count}_S{args.same_count}_A{angle_scale:g}"
        started = time.perf_counter()
        row = {"candidate_id": candidate_id, "mixed_count": args.mixed_count, "same_count_per_spin": args.same_count, "angle_scale": float(angle_scale), "status": "COMPLETED"}
        try:
            samples, metrics = sample(mixed, same, float(angle_scale), args.shots, 20260826 + index, args.max_states)
            arrays[candidate_id] = samples
            row["state_metrics"] = metrics
            row["analysis"] = analyze(samples, h1e, eri, ecore)
        except Exception as exc:
            row["status"] = "RUNTIME_OR_STATE_LIMIT"
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["wall_time_s"] = time.perf_counter() - started
        results.append(row)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_SPIN_COMPLETE_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "selection_policy": "canonical-FCIDUMP MP2-ranked mixed-spin and same-spin alpha/beta doubles; no public or DMRG support used",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "mixed_count": int(args.mixed_count),
        "same_count_per_spin": int(args.same_count),
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "ranked_mixed_generators": mixed,
        "ranked_same_generators": same,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
