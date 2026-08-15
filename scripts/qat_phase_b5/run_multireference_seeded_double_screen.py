"""Screen a target-free multi-reference seeded correlated sampler.

Each circuit begins from one Hamiltonian-ranked determinant seed in the exact
(15,15) sector and applies a shallow mixed-spin double-rotation layer.  The
seed is prepared as a computational-basis initial state; this is a local
hardware-realistic control on HF initialization, not a claim of quantum
advantage.  Seeds use only canonical-FCIDUMP MP2 amplitudes and no public or
measured determinant support.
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
    forward_pair,
    load_fcidump,
)

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/multireference_seeded_double_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build_seeds(records: list[dict], count: int) -> list[dict]:
    seeds = [{"seed_id": "hf", "alpha": HF, "beta": HF, "source_generator": None, "source_score": None}]
    seen = {(HF, HF)}
    for row in records:
        generator = tuple(int(value) for value in row["generator"])
        seed = forward_pair(HF, HF, generator)
        if seed is None:
            continue
        alpha, beta, sign = seed
        key = (int(alpha), int(beta))
        if key in seen:
            continue
        seen.add(key)
        seeds.append({"seed_id": f"double_seed_{len(seeds):03d}", "alpha": int(alpha), "beta": int(beta), "source_generator": list(generator), "source_score": float(row["score"]), "fermionic_sign": int(sign)})
        if len(seeds) >= count:
            break
    if len(seeds) < count:
        raise RuntimeError(f"only {len(seeds)} unique HF-connected seeds available for requested {count}")
    return seeds


def sample_seed(seed: dict, generators: list[dict], angle_scale: float, shots: int, rng: np.random.Generator, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(int(seed["alpha"]), int(seed["beta"])): 1.0 + 0.0j}
    maximum = max(abs(float(generators[0]["mp2_amplitude"])), 1e-12)
    angles = []
    for row in generators:
        generator = tuple(int(value) for value in row["generator"])
        sign = -1.0 if float(rng.random()) < 0.5 else 1.0
        theta = float(sign * angle_scale * abs(float(row["mp2_amplitude"])) / maximum)
        angles.append(theta)
        state = apply_rotation(state, generator, theta, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"seed_id": seed["seed_id"], "state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "angles": angles}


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
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"shots": len(rows), "valid_shots": len(valid), "particle_sector_valid_rate": len(valid) / len(rows) if len(rows) else 0.0, "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--seed-counts", nargs="+", type=int, default=[16, 32])
    parser.add_argument("--shots-per-seed", type=int, default=32)
    parser.add_argument("--double-count", type=int, default=8)
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60])
    parser.add_argument("--seed", type=int, default=20261100)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots_per_seed <= 0 or args.double_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.seed_counts + args.angle_scales):
        parser.error("shots, double-count, seed-counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    records, _, _ = build_mp2_scores(h1e, eri)
    generators = records[: args.double_count]
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for seed_count in args.seed_counts:
        seeds = build_seeds(records, int(seed_count))
        for scale in args.angle_scales:
            candidate_id = f"multireference_seeded_double_S{seed_count}_D{args.double_count}_A{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "seed_count": int(seed_count), "double_count": int(args.double_count), "angle_scale": float(scale), "status": "COMPLETED", "seeds": seeds}
            try:
                rng = np.random.default_rng(int(args.seed) + ordinal)
                member_rows, member_metrics = [], []
                for seed in seeds:
                    samples, metrics = sample_seed(seed, generators, float(scale), args.shots_per_seed, rng, args.max_states)
                    member_rows.append(samples)
                    member_metrics.append(metrics)
                samples = np.concatenate(member_rows, axis=0)
                arrays[candidate_id] = samples
                row["member_metrics"] = member_metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
            print(json.dumps({"candidate_id": candidate_id, "status": row["status"], "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_MULTIREFERENCE_SEEDED_DOUBLE_SCREEN", "system": "2fe_2s_30e_20o", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "proposal_policy": "uniform shot allocation over HF plus canonical-FCIDUMP MP2-ranked double-excitation seeds, followed by a shallow mixed-spin double layer; no public or measured support", "architecture": "multi-reference computational-basis seeded correlated double ensemble", "seed_counts": [int(value) for value in args.seed_counts], "shots_per_seed": int(args.shots_per_seed), "double_count": int(args.double_count), "angle_scales": [float(value) for value in args.angle_scales], "max_states": int(args.max_states), "backend": "exact sparse fixed-sector determinant rotation", "raw_sample_archive": str(archive.relative_to(ROOT)), "ranked_generators": generators, "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "results": results, "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
