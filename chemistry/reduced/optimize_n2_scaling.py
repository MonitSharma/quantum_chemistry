"""Resumable local scaling study for the N2 24q and 28q reduced systems.

This driver is intentionally separate from ``run_n2_tournament.py``.  It is a
diagnostic/tuning experiment, not a winner-selection tournament.  It sweeps:

* spanning-graph repetition count;
* independent, seeded perturbations of the factorized LUCJ parameters;
* nested shot counts and sampling seeds;
* S-CORE iteration count, initialization, recovery seed, and optional cap.

Every expensive sample stream and every evaluation is written atomically under a
stable configuration hash.  Re-running the same command resumes completed work.
Postselection and S-CORE are reported separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import ffsim
import numpy as np
from qiskit_addon_sqd.fermion import recover_configurations, solve_fermion

WORKSPACE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "sqd"))
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "reduced"))

from lucj import build_lucj, spanning_pairs
from lucj_to_guppy import lucj_qiskit_circuit
from run_n2_tournament import circuit_fingerprint, load_system
from run_reduced import inject_bitflip, postselect_energy, sample
from sqd_core import bitstrings_to_ci_strs, filter_by_particle_number
from sqd_recovery import shots_to_bool_matrix


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Resumable local 24q/28q spanning-ansatz scaling study"
    )
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument("--sizes", nargs="+", default=["24q", "28q"])
    parser.add_argument("--reps", type=int, nargs="+", default=[2, 3])
    parser.add_argument(
        "--parameter-jitters",
        type=float,
        nargs="+",
        default=[0.0, 0.01],
        help="Gaussian perturbation scale relative to parameter RMS",
    )
    parser.add_argument(
        "--initialization-seeds",
        type=int,
        nargs="+",
        default=[0, 1, 2],
        help="Seeds for parameter perturbations; zero-jitter is deduplicated",
    )
    parser.add_argument("--sampling-seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--shots", type=int, nargs="+", default=[2000, 5000, 10000])
    parser.add_argument("--noise", type=float, default=0.03)
    parser.add_argument("--factorization-maxiter", type=int, default=150)
    parser.add_argument("--score-iters", type=int, nargs="+", default=[1, 3, 5])
    parser.add_argument("--score-inits", nargs="+", default=["hf", "measured"])
    parser.add_argument("--recovery-seeds", type=int, nargs="+", default=[0])
    parser.add_argument(
        "--score-caps",
        type=int,
        nargs="+",
        default=[0],
        help="Maximum recovered configurations; 0 means uncapped",
    )
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument(
        "--max-new-evaluations",
        type=int,
        default=0,
        help="Stop after this many new evaluations; 0 completes the grid",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print the grid without building circuits",
    )
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def stable_id(value, length: int = 16) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()[:length]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_save_npz(path: Path, **arrays) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".npz", dir=path.parent
    )
    os.close(descriptor)
    try:
        np.savez_compressed(tmp_name, **arrays)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def validate_args(args: argparse.Namespace) -> None:
    supported_sizes = {"24q", "28q"}
    unknown = sorted(set(args.sizes).difference(supported_sizes))
    if unknown:
        raise ValueError(f"Scaling driver only supports 24q/28q, not {unknown}")
    if any(value < 1 for value in args.reps):
        raise ValueError("--reps values must be positive")
    if any(value < 0 for value in args.parameter_jitters):
        raise ValueError("--parameter-jitters values cannot be negative")
    if any(value < 1 for value in args.shots):
        raise ValueError("--shots values must be positive")
    if any(value < 1 for value in args.score_iters):
        raise ValueError("--score-iters values must be positive")
    if any(value < 0 for value in args.score_caps):
        raise ValueError("--score-caps values cannot be negative")
    if not 0 <= args.noise < 1:
        raise ValueError("--noise must be in [0, 1)")
    unknown_inits = sorted(set(args.score_inits).difference({"hf", "measured"}))
    if unknown_inits:
        raise ValueError(f"Unknown S-CORE initializations: {unknown_inits}")


def candidate_specs(args: argparse.Namespace) -> list[dict]:
    specs = []
    for reps in sorted(set(args.reps)):
        for jitter in sorted(set(args.parameter_jitters)):
            seeds = [min(args.initialization_seeds)] if jitter == 0 else args.initialization_seeds
            for init_seed in sorted(set(seeds)):
                specs.append(
                    {
                        "reps": reps,
                        "parameter_jitter": float(jitter),
                        "initialization_seed": init_seed,
                        "factorization_maxiter": args.factorization_maxiter,
                    }
                )
    return specs


def evaluation_specs(args: argparse.Namespace) -> list[dict]:
    return [
        {
            "shots": shots,
            "sampling_seed": sampling_seed,
            "score_iterations": score_iterations,
            "score_initialization": score_initialization,
            "recovery_seed": recovery_seed,
            "score_cap": score_cap,
        }
        for sampling_seed in sorted(set(args.sampling_seeds))
        for shots in sorted(set(args.shots))
        for score_iterations in sorted(set(args.score_iters))
        for score_initialization in sorted(set(args.score_inits))
        for recovery_seed in sorted(set(args.recovery_seeds))
        for score_cap in sorted(set(args.score_caps))
    ]


def build_candidate(system: dict, spec: dict) -> tuple[object, tuple, object, dict]:
    pairs = spanning_pairs(system["t1"], system["t2"], system["norb"])
    operator, _ = build_lucj(
        system["t1"],
        system["t2"],
        system["norb"],
        n_reps=spec["reps"],
        interaction_pairs=pairs,
        optimize=True,
        optimize_options={"maxiter": spec["factorization_maxiter"]},
    )
    params = np.asarray(operator.to_parameters(interaction_pairs=pairs), dtype=float)
    parameter_rms = float(np.sqrt(np.mean(params * params))) if len(params) else 0.0
    absolute_jitter = spec["parameter_jitter"] * max(parameter_rms, 1e-12)
    if absolute_jitter:
        rng = np.random.default_rng(spec["initialization_seed"])
        params = params + rng.normal(0.0, absolute_jitter, size=params.shape)
        operator = ffsim.UCJOpSpinBalanced.from_parameters(
            params,
            norb=system["norb"],
            n_reps=spec["reps"],
            interaction_pairs=pairs,
            with_final_orbital_rotation=operator.final_orbital_rotation is not None,
        )
    circuit = lucj_qiskit_circuit(operator, system["norb"], system["nelec"])
    metadata = {
        **spec,
        "parameter_count": int(len(params)),
        "parameter_rms": parameter_rms,
        "absolute_jitter_sigma": absolute_jitter,
        "same_spin_pairs": len(pairs[0]),
        "opposite_spin_pairs": len(pairs[1]),
        "two_qubit_gates": sum(
            instruction.operation.num_qubits == 2 for instruction in circuit.data
        ),
        "circuit_sha256": circuit_fingerprint(circuit),
    }
    return operator, pairs, circuit, metadata


def project_occupancies(values: np.ndarray, target: int) -> np.ndarray:
    """Euclidean projection onto [0,1]^n with the requested electron sum."""
    values = np.asarray(values, dtype=float)
    low, high = -2.0, 2.0
    for _ in range(80):
        shift = (low + high) / 2
        total = float(np.clip(values + shift, 0.0, 1.0).sum())
        if total < target:
            low = shift
        else:
            high = shift
    return np.clip(values + (low + high) / 2, 0.0, 1.0)


def initial_occupancies(shots: np.ndarray, norb: int, nelec, mode: str):
    na, nb = nelec
    if mode == "hf":
        occ_a = np.zeros(norb)
        occ_b = np.zeros(norb)
        occ_a[:na] = 1.0
        occ_b[:nb] = 1.0
        return occ_a, occ_b
    alpha = np.asarray(shots[:, :norb], dtype=float).mean(axis=0)
    beta = np.asarray(shots[:, norb : 2 * norb], dtype=float).mean(axis=0)
    return project_occupancies(alpha, na), project_occupancies(beta, nb)


def score_recovery_detailed(
    shots: np.ndarray,
    system: dict,
    *,
    n_iter: int,
    seed: int,
    initialization: str,
    cap: int,
) -> dict:
    norb = system["norb"]
    na, nb = system["nelec"]
    matrix = shots_to_bool_matrix(shots, norb)
    probabilities = np.ones(len(matrix), dtype=float) / len(matrix)
    occupancies = initial_occupancies(shots, norb, system["nelec"], initialization)
    history = []
    unique_recovered = None
    recovered_weights = None
    for iteration in range(n_iter):
        recovered, recovered_probabilities = recover_configurations(
            matrix,
            probabilities,
            occupancies,
            na,
            nb,
            rand_seed=seed + iteration,
        )
        unique_recovered, inverse = np.unique(
            recovered, axis=0, return_inverse=True
        )
        recovered_probabilities = np.asarray(recovered_probabilities, dtype=float)
        if recovered_probabilities.shape != (len(recovered),):
            recovered_probabilities = probabilities
        recovered_weights = np.bincount(
            inverse, weights=recovered_probabilities, minlength=len(unique_recovered)
        )
        if cap and len(unique_recovered) > cap:
            keep = np.argsort(recovered_weights, kind="stable")[-cap:]
            unique_recovered = unique_recovered[keep]
            recovered_weights = recovered_weights[keep]
        energy, _, occupancies, spin = solve_fermion(
            unique_recovered,
            system["h1e"],
            system["eri"],
            open_shell=True,
            spin_sq=0.0,
        )
        history.append(float(energy + system["ecore"]))
    beta_rows = unique_recovered[:, :norb]
    alpha_rows = unique_recovered[:, norb:]
    unique_alpha = len(np.unique(alpha_rows, axis=0))
    unique_beta = len(np.unique(beta_rows, axis=0))
    return {
        "energy_Ha": history[-1],
        "error_mHa": (history[-1] - system["e_fci"]) * 1000.0,
        "history_Ha": history,
        "recovered_joint_configurations": int(len(unique_recovered)),
        "recovered_unique_alpha": int(unique_alpha),
        "recovered_unique_beta": int(unique_beta),
        "recovered_product_dimension": int(unique_alpha * unique_beta),
        "recovered_effective_support": effective_support(recovered_weights),
    }


def effective_support(weights) -> float:
    weights = np.asarray(weights, dtype=float)
    total = float(weights.sum())
    if total <= 0:
        return 0.0
    probabilities = weights[weights > 0] / total
    return float(np.exp(-np.sum(probabilities * np.log(probabilities))))


def shot_diagnostics(shots: np.ndarray, system: dict) -> dict:
    packed = [np.packbits(row).tobytes() for row in np.asarray(shots, dtype=np.uint8)]
    counts = np.asarray(sorted(Counter(packed).values(), reverse=True), dtype=float)
    strsa, strsb = bitstrings_to_ci_strs(
        shots, system["norb"], order="alpha_then_beta"
    )
    valid_a, valid_b = filter_by_particle_number(strsa, strsb, system["nelec"])
    valid_pairs = set(zip(map(int, valid_a), map(int, valid_b)))
    unique_alpha = len(np.unique(valid_a))
    unique_beta = len(np.unique(valid_b))
    return {
        "raw_unique_bitstrings": int(len(counts)),
        "raw_effective_support": effective_support(counts),
        "raw_top1_mass_pct": float(100.0 * counts[:1].sum() / len(shots)),
        "raw_top10_mass_pct": float(100.0 * counts[:10].sum() / len(shots)),
        "valid_shots": int(len(valid_a)),
        "valid_shots_pct": float(100.0 * len(valid_a) / len(shots)),
        "valid_unique_joint_configurations": int(len(valid_pairs)),
        "valid_unique_alpha": int(unique_alpha),
        "valid_unique_beta": int(unique_beta),
        "postselection_product_dimension": int(unique_alpha * unique_beta),
    }


def summarize(out_dir: Path, manifest: dict) -> None:
    rows = []
    for path in sorted((out_dir / "evaluations").glob("*.json")):
        try:
            rows.append(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    groups = defaultdict(list)
    for row in rows:
        key = (
            row["size"],
            row["candidate"]["reps"],
            row["candidate"]["parameter_jitter"],
            row["evaluation"]["shots"],
            row["evaluation"]["score_iterations"],
            row["evaluation"]["score_initialization"],
            row["evaluation"]["score_cap"],
        )
        groups[key].append(row)
    aggregates = []
    for key, members in groups.items():
        score_errors = np.asarray(
            [member["score"]["error_mHa"] for member in members], dtype=float
        )
        post_errors = np.asarray(
            [member["postselection"]["error_mHa"] for member in members], dtype=float
        )
        aggregates.append(
            {
                "size": key[0],
                "reps": key[1],
                "parameter_jitter": key[2],
                "shots": key[3],
                "score_iterations": key[4],
                "score_initialization": key[5],
                "score_cap": key[6],
                "replicates": len(members),
                "mean_score_error_mHa": float(score_errors.mean()),
                "std_score_error_mHa": float(score_errors.std()),
                "mean_postselection_error_mHa": float(post_errors.mean()),
                "mean_valid_shots_pct": float(
                    np.mean([m["diagnostics"]["valid_shots_pct"] for m in members])
                ),
                "mean_valid_unique_joint": float(
                    np.mean(
                        [
                            m["diagnostics"]["valid_unique_joint_configurations"]
                            for m in members
                        ]
                    )
                ),
                "mean_recovered_joint": float(
                    np.mean(
                        [
                            m["score"]["recovered_joint_configurations"]
                            for m in members
                        ]
                    )
                ),
            }
        )
    aggregates.sort(
        key=lambda row: (row["size"], row["mean_score_error_mHa"], row["shots"])
    )
    payload = {
        "generated_utc": utc_now(),
        "experiment_id": manifest["experiment_id"],
        "completed_evaluations": len(rows),
        "aggregates": aggregates,
    }
    atomic_write_json(out_dir / "SCALING_RESULTS.json", payload)
    lines = [
        "# N2 24q/28q local scaling diagnostics",
        "",
        f"Generated UTC: `{payload['generated_utc']}`",
        f"Completed evaluations: `{len(rows)}`",
        "",
        "Postselection and S-CORE remain separate throughout this report.",
        "",
        "| Size | Reps | Jitter | Shots | S-CORE iters/init/cap | Reps. | "
        "S-CORE error (mHa) | Postselection error (mHa) | Valid % | "
        "Valid/recovered joint configs |",
        "|---|---:|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for row in aggregates:
        cap = row["score_cap"] or "none"
        lines.append(
            f"| {row['size']} | {row['reps']} | {row['parameter_jitter']:.3g} | "
            f"{row['shots']} | {row['score_iterations']}/"
            f"{row['score_initialization']}/{cap} | {row['replicates']} | "
            f"{row['mean_score_error_mHa']:.3f} ± "
            f"{row['std_score_error_mHa']:.3f} | "
            f"{row['mean_postselection_error_mHa']:.3f} | "
            f"{row['mean_valid_shots_pct']:.1f} | "
            f"{row['mean_valid_unique_joint']:.1f}/"
            f"{row['mean_recovered_joint']:.1f} |"
        )
    (out_dir / "SCALING_SUMMARY.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def main() -> None:
    args = parse_args()
    validate_args(args)
    analysis_dir = args.analysis_dir.expanduser().resolve()
    systems = {}
    system_files = {}
    for size in args.sizes:
        path = analysis_dir / f"n2_{size}.npz"
        if not path.is_file():
            raise FileNotFoundError(path)
        systems[size] = load_system(path)
        system_files[size] = {
            "path": str(path),
            "sha256": file_sha256(path),
        }
    candidates = candidate_specs(args)
    evaluations = evaluation_specs(args)
    experiment_config = {
        "schema_version": 2,
        "implementation": {
            "driver_sha256": file_sha256(Path(__file__).resolve()),
            "run_reduced_sha256": file_sha256(
                WORKSPACE_DIR / "chemistry" / "reduced" / "run_reduced.py"
            ),
            "sqd_core_sha256": file_sha256(
                WORKSPACE_DIR / "chemistry" / "sqd" / "sqd_core.py"
            ),
            "postselection_solver": "qiskit-addon-sqd solve_fermion",
            "subspace_convention": "Cartesian product of unique alpha/beta strings",
        },
        "sizes": args.sizes,
        "systems": system_files,
        "noise": args.noise,
        "candidates": candidates,
        "evaluations": evaluations,
    }
    experiment_id = stable_id(experiment_config)
    out_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else analysis_dir / f"scaling_24q_28q_{experiment_id}"
    )
    manifest = {
        **experiment_config,
        "experiment_id": experiment_id,
        "created_utc": utc_now(),
        "out_dir": str(out_dir),
        "resumable": True,
    }
    if args.dry_run:
        total_candidates = len(args.sizes) * len(candidates)
        total_evaluations = total_candidates * len(evaluations)
        print(canonical_json(manifest))
        print(f"Candidates: {total_candidates}; evaluations: {total_evaluations}")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "MANIFEST.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing["experiment_id"] != experiment_id:
            raise RuntimeError(f"Manifest mismatch in {out_dir}")
        manifest = existing
    else:
        atomic_write_json(manifest_path, manifest)

    max_shots = max(args.shots)
    new_evaluations = 0
    stop = False
    for size, system in systems.items():
        if stop:
            break
        print(
            f"{size}: CAS({sum(system['nelec'])}e,{system['norb']}o), "
            f"FCI={system['e_fci']:.9f} Ha"
        )
        for candidate_spec in candidates:
            if stop:
                break
            candidate_id = stable_id({"size": size, **candidate_spec})
            operator, pairs, circuit, candidate = build_candidate(
                system, candidate_spec
            )
            candidate["candidate_id"] = candidate_id
            candidate["size"] = size
            candidate_path = out_dir / "candidates" / f"{candidate_id}.json"
            if not candidate_path.exists():
                atomic_write_json(candidate_path, candidate)
                atomic_save_npz(
                    out_dir / "candidates" / f"{candidate_id}.npz",
                    parameters=np.asarray(
                        operator.to_parameters(interaction_pairs=pairs), dtype=float
                    ),
                    pairs_same_spin=np.asarray(pairs[0], dtype=int),
                    pairs_opposite_spin=np.asarray(pairs[1], dtype=int),
                )
            print(
                f"  candidate={candidate_id} reps={candidate['reps']} "
                f"jitter={candidate['parameter_jitter']:.3g} "
                f"init={candidate['initialization_seed']} "
                f"2q={candidate['two_qubit_gates']}"
            )
            for sampling_seed in sorted(set(args.sampling_seeds)):
                sample_key = {
                    "candidate_id": candidate_id,
                    "sampling_seed": sampling_seed,
                    "max_shots": max_shots,
                    "noise": args.noise,
                }
                sample_id = stable_id(sample_key)
                sample_path = out_dir / "samples" / f"{sample_id}.npz"
                if sample_path.exists():
                    with np.load(sample_path, allow_pickle=False) as archive:
                        noisy = archive["noisy"]
                else:
                    raw = sample(circuit, n_shots=max_shots, seed=sampling_seed)
                    noisy = inject_bitflip(
                        raw, args.noise, seed=1000003 + sampling_seed
                    )
                    atomic_save_npz(sample_path, raw=raw, noisy=noisy)
                for evaluation in evaluations:
                    if evaluation["sampling_seed"] != sampling_seed:
                        continue
                    evaluation_key = {
                        "candidate_id": candidate_id,
                        "noise": args.noise,
                        **evaluation,
                    }
                    evaluation_id = stable_id(evaluation_key)
                    evaluation_path = (
                        out_dir / "evaluations" / f"{evaluation_id}.json"
                    )
                    if evaluation_path.exists():
                        continue
                    subset = noisy[: evaluation["shots"]]
                    diagnostics = shot_diagnostics(subset, system)
                    post_energy, _ = postselect_energy(subset, system)
                    score = score_recovery_detailed(
                        subset,
                        system,
                        n_iter=evaluation["score_iterations"],
                        seed=evaluation["recovery_seed"],
                        initialization=evaluation["score_initialization"],
                        cap=evaluation["score_cap"],
                    )
                    row = {
                        "schema_version": 1,
                        "generated_utc": utc_now(),
                        "experiment_id": experiment_id,
                        "evaluation_id": evaluation_id,
                        "size": size,
                        "candidate": candidate,
                        "evaluation": {**evaluation, "noise": args.noise},
                        "diagnostics": diagnostics,
                        "postselection": {
                            "energy_Ha": float(post_energy),
                            "error_mHa": float(
                                (post_energy - system["e_fci"]) * 1000.0
                            ),
                        },
                        "score": score,
                    }
                    atomic_write_json(evaluation_path, row)
                    new_evaluations += 1
                    print(
                        f"    {evaluation_id} shots={evaluation['shots']} "
                        f"seed={sampling_seed} valid={diagnostics['valid_shots_pct']:.1f}% "
                        f"joint={diagnostics['valid_unique_joint_configurations']}/"
                        f"{score['recovered_joint_configurations']} "
                        f"post={row['postselection']['error_mHa']:.3f} "
                        f"score={score['error_mHa']:.3f} mHa"
                    )
                    summarize(out_dir, manifest)
                    if (
                        args.max_new_evaluations
                        and new_evaluations >= args.max_new_evaluations
                    ):
                        stop = True
                        break
                if stop:
                    break
    summarize(out_dir, manifest)
    print(f"Completed {new_evaluations} new evaluations")
    print(f"Report: {out_dir / 'SCALING_SUMMARY.md'}")


if __name__ == "__main__":
    main()
