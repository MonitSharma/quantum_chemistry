#!/usr/bin/env python3
"""Build immutable CUDA-Q shot pools and replay AutoSQD policies overnight."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))
sys.path.insert(0, str(ROOT / "chemistry" / "reduced"))
sys.path.insert(0, str(ROOT / "chemistry" / "auto_sqd"))

from cudaq_bridge import qiskit_to_cudaq
from run_n2_tournament import load_system, prepare_candidate
from replay import atomic_json, load_policy, run_replay, stable_seed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, default=ROOT / "analysis" / "retained_mps_analysis")
    parser.add_argument("--sizes", nargs="+", default=["16q"])
    parser.add_argument("--variants", nargs="+", default=["S", "D1", "D2", "Truncated-LUCJ", "Spanning-Ansatz"])
    parser.add_argument("--seeds", type=int, nargs="+", default=[11, 17, 23])
    parser.add_argument("--max-shots-per-candidate", type=int, default=4096)
    parser.add_argument("--shot-budgets", type=int, nargs="+", default=[512, 1024, 2048])
    parser.add_argument("--chunk", type=int, default=64)
    parser.add_argument("--noise", type=float, nargs="+", default=[0.0, 0.03])
    parser.add_argument("--target", choices=["nvidia", "tensornet-mps"], default="nvidia")
    parser.add_argument("--mps-bond", type=int, default=128)
    parser.add_argument("--mps-abs-cutoff", default="1e-8")
    parser.add_argument("--mps-relative-cutoff", default="1e-8")
    parser.add_argument("--fp32", action="store_true")
    parser.add_argument("--n-reps", type=int, default=2)
    parser.add_argument("--truncated-reps", type=int, default=1)
    parser.add_argument("--spanning-reps", type=int, default=2)
    parser.add_argument("--spanning-maxiter", type=int, default=100)
    parser.add_argument("--policy-file", type=Path, default=ROOT / "chemistry" / "auto_sqd" / "experiment.py")
    parser.add_argument("--policies", nargs="+", choices=["equal", "novelty", "experiment"], default=["equal", "novelty", "experiment"])
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "autosqd_overnight")
    parser.add_argument("--cache-only", action="store_true")
    parser.add_argument("--replay-only", action="store_true")
    return parser.parse_args()


def configure_cudaq(args: argparse.Namespace):
    if args.target == "tensornet-mps":
        os.environ["CUDAQ_MPS_MAX_BOND"] = str(args.mps_bond)
        os.environ["CUDAQ_MPS_ABS_CUTOFF"] = str(args.mps_abs_cutoff)
        os.environ["CUDAQ_MPS_RELATIVE_CUTOFF"] = str(args.mps_relative_cutoff)
    import cudaq
    if args.target == "tensornet-mps" and args.fp32:
        cudaq.set_target("tensornet-mps", option="fp32")
    else:
        cudaq.set_target(args.target)
    return cudaq


def counts_to_array(result, permutation_seed: int) -> np.ndarray:
    rows: list[list[int]] = []
    for bitstring, count in result.items():
        bits = [int(bit) for bit in reversed(bitstring)]
        rows.extend([bits] * int(count))
    array = np.asarray(rows, dtype=np.int8)
    np.random.default_rng(permutation_seed).shuffle(array)
    return array


def sample_candidate(*, circuit, shots: int, target: str, seed: int, cudaq) -> np.ndarray:
    import qiskit
    measured = circuit.copy()
    measured.measure_all()
    transpiled = qiskit.transpile(
        measured,
        basis_gates=["rx", "ry", "rz", "cx", "h", "x", "y", "z", "s", "sdg", "t", "tdg"],
        optimization_level=0,
        seed_transpiler=seed,
    )
    kernel = qiskit_to_cudaq(transpiled)
    if target != "tensornet-mps":
        cudaq.set_random_seed(seed)
    return counts_to_array(cudaq.sample(kernel, shots_count=shots), permutation_seed=seed)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    args = parse_args()
    args.analysis_dir = args.analysis_dir.expanduser().resolve()
    args.out_dir = args.out_dir.expanduser().resolve()
    args.policy_file = args.policy_file.expanduser().resolve()
    if args.max_shots_per_candidate < max(args.shot_budgets):
        raise ValueError("--max-shots-per-candidate must be at least the largest --shot-budgets value")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    cudaq = configure_cudaq(args)
    import qiskit

    policy_module = load_policy(args.policy_file)
    build_args = SimpleNamespace(
        n_reps=args.n_reps, truncated_reps=args.truncated_reps,
        spanning_reps=args.spanning_reps, spanning_maxiter=args.spanning_maxiter,
    )
    campaign_path = args.out_dir / "campaign_summary.json"
    if campaign_path.is_file():
        campaign_summaries = json.loads(campaign_path.read_text(encoding="utf-8")).get("runs", [])
    else:
        campaign_summaries = []
    for size in args.sizes:
        system_path = args.analysis_dir / f"n2_{size}.npz"
        if not system_path.is_file():
            raise FileNotFoundError(system_path)
        system = load_system(system_path)
        system_sha256 = sha256_file(system_path)
        system["_system_sha256"] = system_sha256
        prepared = {variant: prepare_candidate(system, size, variant, build_args) for variant in args.variants}
        candidate_metadata = {
            variant: {"candidate_id": variant, "two_qubit_gates": int(row["two_qubit_gates"]), "circuit_sha256": row["circuit_sha256"], "n_reps": int(row["n_reps"])}
            for variant, row in prepared.items()
        }
        for seed in args.seeds:
            cache_dir = args.out_dir / "cache" / size / f"seed_{seed}"
            cache_dir.mkdir(parents=True, exist_ok=True)
            pools: dict[str, np.ndarray] = {}
            for variant, row in prepared.items():
                cache_path = cache_dir / f"{variant}.npy"
                metadata_path = cache_dir / f"{variant}.json"
                if args.replay_only and not cache_path.is_file():
                    raise FileNotFoundError(cache_path)
                expected_metadata = {
                    **candidate_metadata[variant],
                    "system_sha256": system_sha256,
                    "sampling_seed": seed,
                    "target": args.target,
                    "shots": args.max_shots_per_candidate,
                    "n_qubits": int(row["circuit"].num_qubits),
                    "cudaq_version": getattr(cudaq, "__version__", "unknown"),
                    "qiskit_version": getattr(qiskit, "__version__", "unknown"),
                    "transpilation_basis": ["rx", "ry", "rz", "cx", "h", "x", "y", "z", "s", "sdg", "t", "tdg"],
                    "mps_bond": args.mps_bond if args.target == "tensornet-mps" else None,
                    "mps_abs_cutoff": str(args.mps_abs_cutoff) if args.target == "tensornet-mps" else None,
                    "mps_relative_cutoff": str(args.mps_relative_cutoff) if args.target == "tensornet-mps" else None,
                    "bit_order": "q0_to_qn_minus_1",
                }
                if cache_path.is_file():
                    if not metadata_path.is_file():
                        raise RuntimeError(f"Cache metadata missing; refusing stale cache: {metadata_path}")
                    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                    for key, expected in expected_metadata.items():
                        if metadata.get(key) != expected:
                            raise RuntimeError(f"Cache metadata mismatch for {cache_path}: {key} expected {expected!r}, got {metadata.get(key)!r}")
                    if metadata.get("array_sha256") != sha256_file(cache_path):
                        raise RuntimeError(f"Cached array hash mismatch: {cache_path}")
                    pool = np.load(cache_path, allow_pickle=False)
                    if len(pool) != args.max_shots_per_candidate:
                        raise RuntimeError(f"Cached shot count mismatch: {cache_path}")
                else:
                    print(f"[sample] size={size} seed={seed} variant={variant} target={args.target} shots={args.max_shots_per_candidate}", flush=True)
                    pool = sample_candidate(circuit=row["circuit"], shots=args.max_shots_per_candidate, target=args.target, seed=seed, cudaq=cudaq)
                    np.save(cache_path, pool)
                    atomic_json(metadata_path, {
                        **expected_metadata,
                        "size": size,
                        "posthoc_permutation_seed": seed,
                        "array_sha256": sha256_file(cache_path),
                    })
                pools[variant] = pool
            if args.cache_only:
                continue
            for noise_probability in args.noise:
                for shot_budget in args.shot_budgets:
                    for policy_kind in args.policies:
                        run_dir = args.out_dir / "runs" / size / f"seed_{seed}" / f"noise_{noise_probability:.4f}" / f"budget_{shot_budget}" / policy_kind
                        print(f"[replay] size={size} seed={seed} noise={noise_probability} budget={shot_budget} policy={policy_kind}", flush=True)
                        summary = run_replay(
                            system=system, pools=pools, candidate_metadata=candidate_metadata,
                            policy_module=policy_module, policy_kind=policy_kind,
                            shot_budget=shot_budget, default_chunk=args.chunk,
                            noise_probability=noise_probability,
                            recovery_seed=stable_seed(size, seed, noise_probability, shot_budget),
                            output_dir=run_dir,
                        )
                        campaign_entry = {"size": size, "seed": seed, **summary}
                        campaign_summaries = [
                            row for row in campaign_summaries
                            if row.get("config_hash") != summary.get("config_hash")
                        ]
                        campaign_summaries.append(campaign_entry)
                        atomic_json(campaign_path, {"runs": campaign_summaries})
    print(f"Wrote results to {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
