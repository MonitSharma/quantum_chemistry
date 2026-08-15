"""Screen a shot-level randomized ensemble of correlated double circuits.

Each member starts from HF and applies a shallow, canonical-FCIDUMP-ranked
mixed-spin double-rotation circuit.  The circuit member is randomized before
sampling, so the aggregate proposal is a mixture of distinct correlated
circuits rather than one coherent repeated-double circuit.  The design uses
no public determinant support or measured output and remains a zero-HQC local
diagnostic.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
)

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/randomized_double_ensemble_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def sample_member(
    records: list[dict],
    rng: np.random.Generator,
    pool_size: int,
    generator_count: int,
    elite_count: int,
    angle_scale: float,
    shots: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    pool = records[:pool_size]
    if generator_count > len(pool):
        raise ValueError("generator-count cannot exceed pool-size")
    elite = min(int(elite_count), int(generator_count), len(pool))
    selected_indices = list(range(elite))
    remaining = np.asarray([index for index in range(len(pool)) if index not in selected_indices], dtype=int)
    weights = np.asarray([abs(float(pool[index]["mp2_amplitude"])) for index in remaining], dtype=float)
    if not np.isfinite(weights).all() or float(weights.sum()) <= 0.0:
        weights = np.ones(len(remaining), dtype=float)
    weights /= weights.sum()
    if generator_count > elite:
        selected_indices.extend(
            int(index)
            for index in rng.choice(remaining, size=generator_count - elite, replace=False, p=weights)
        )
    generators = [tuple(int(value) for value in pool[index]["generator"]) for index in selected_indices]
    maximum = max(abs(float(records[0]["mp2_amplitude"])), 1e-12)
    angles = []
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for generator in generators:
        record = next(row for row in pool if tuple(row["generator"]) == generator)
        magnitude = abs(float(record["mp2_amplitude"])) / maximum
        sign = -1.0 if float(rng.random()) < 0.5 else 1.0
        theta = float(sign * angle_scale * magnitude)
        angles.append(theta)
        state = apply_rotation(state, generator, theta, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    sample_indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in sample_indices],
        dtype=bool,
    )
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "generators": [list(generator) for generator in generators],
        "angles": angles,
    }


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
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
    hf = get_hf_determinant(*NELEC)
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "particle_sector_valid_rate": float(len(valid) / len(rows)) if len(rows) else 0.0,
        "unique_valid_determinants": int(len(ordering)),
        "mixed_spin_valid_shots": int(sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid)),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--circuit-count", type=int, default=32)
    parser.add_argument("--shots-per-circuit", type=int, default=32)
    parser.add_argument("--generator-count", type=int, default=8)
    parser.add_argument("--pool-size", type=int, default=256)
    parser.add_argument("--elite-count", type=int, default=2)
    parser.add_argument("--angle-scale", type=float, default=0.35)
    parser.add_argument("--seed", type=int, default=20261080)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.circuit_count, args.shots_per_circuit, args.generator_count, args.pool_size, args.max_states) <= 0 or args.elite_count < 0 or args.elite_count > args.generator_count or args.angle_scale <= 0:
        parser.error("counts, pool size, max-states, and angle-scale must be positive; elite-count must be between zero and generator-count")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    records, _, _ = build_mp2_scores(h1e, eri)
    if args.pool_size > len(records):
        parser.error(f"pool-size {args.pool_size} exceeds available records {len(records)}")
    rng = np.random.default_rng(int(args.seed))
    results, arrays = [], {}
    started_all = time.perf_counter()
    for ordinal in range(args.circuit_count):
        candidate_id = f"randomized_double_ensemble_member_{ordinal:03d}"
        started = time.perf_counter()
        row = {"candidate_id": candidate_id, "status": "COMPLETED"}
        try:
            samples, metrics = sample_member(
                records,
                rng,
                args.pool_size,
                args.generator_count,
                args.elite_count,
                args.angle_scale,
                args.shots_per_circuit,
                args.max_states,
            )
            arrays[candidate_id] = samples
            row["state_metrics"] = metrics
            row["analysis"] = analyze(samples, h1e, eri, ecore)
        except Exception as exc:
            row["status"] = "RUNTIME_OR_STATE_LIMIT"
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["wall_time_s"] = float(time.perf_counter() - started)
        results.append(row)
        print(json.dumps({
            "candidate_id": candidate_id,
            "status": row["status"],
            "states": row.get("state_metrics", {}).get("state_count"),
            "unique": row.get("analysis", {}).get("unique_valid_determinants"),
        }))
    aggregate = np.concatenate(list(arrays.values()), axis=0) if arrays else np.empty((0, 2 * NORB), dtype=bool)
    aggregate_analysis = analyze(aggregate, h1e, eri, ecore)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, aggregate=aggregate, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_RANDOMIZED_CORRELATED_DOUBLE_ENSEMBLE",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "proposal_policy": "shot-level mixture of distinct shallow canonical-FCIDUMP MP2-ranked mixed-spin double-rotation circuits; no public determinant or measured output is used",
        "architecture": "randomized correlated double ensemble",
        "circuit_count": int(args.circuit_count),
        "shots_per_circuit": int(args.shots_per_circuit),
        "total_shots": int(len(aggregate)),
        "generator_count": int(args.generator_count),
        "pool_size": int(args.pool_size),
        "elite_count": int(args.elite_count),
        "angle_scale": float(args.angle_scale),
        "seed": int(args.seed),
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "aggregate_analysis": aggregate_analysis,
        "member_results": results,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "double_rotations_per_member": int(args.generator_count), "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started_all),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "aggregate": aggregate_analysis, "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
