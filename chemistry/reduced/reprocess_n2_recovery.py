"""Select and validate an S-CORE policy from cached N2 scaling samples.

No circuit is built and no new samples are generated.  Sampling seeds 1 and 2
form the tuning split by default; seed 3 is held out until a single policy has
been selected across both active-space sizes and every available shot prefix.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from qiskit_addon_sqd.fermion import recover_configurations, solve_fermion

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))
sys.path.insert(0, str(WORKSPACE / "chemistry" / "reduced"))

from optimize_n2_scaling import (  # noqa: E402
    effective_support,
    initial_occupancies,
    shot_diagnostics,
    stable_id,
)
from run_n2_tournament import load_system  # noqa: E402
from run_reduced import postselect_energy  # noqa: E402
from sqd_recovery import shots_to_bool_matrix  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tune and validate S-CORE using existing 24q/28q sample caches"
    )
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument("--source-dirs", type=Path, nargs="+", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--tuning-seeds", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--validation-seeds", type=int, nargs="+", default=[3])
    parser.add_argument("--iterations", type=int, nargs="+", default=[1, 2, 3, 5])
    parser.add_argument("--initializations", nargs="+", default=["hf", "measured"])
    parser.add_argument("--caps", type=int, nargs="+", default=[0, 500, 1000])
    parser.add_argument("--recovery-seed", type=int, default=0)
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def validate_args(args: argparse.Namespace) -> None:
    if set(args.tuning_seeds).intersection(args.validation_seeds):
        raise ValueError("Tuning and validation seeds must be disjoint")
    if sorted(set(args.iterations)) != sorted(args.iterations):
        raise ValueError("Iterations must not contain duplicates")
    if any(value < 1 or value > 5 for value in args.iterations):
        raise ValueError("This driver records trajectories through iteration 5")
    if any(value < 0 for value in args.caps):
        raise ValueError("Caps cannot be negative")
    if set(args.initializations).difference({"hf", "measured"}):
        raise ValueError("Initializations must be hf and/or measured")


def recover_trajectory(
    shots: np.ndarray,
    system: dict,
    *,
    initialization: str,
    cap: int,
    recovery_seed: int,
    max_iterations: int,
) -> list[dict]:
    matrix = shots_to_bool_matrix(shots, system["norb"])
    probabilities = np.full(len(matrix), 1.0 / len(matrix))
    occupancies = initial_occupancies(
        shots, system["norb"], system["nelec"], initialization
    )
    na, nb = system["nelec"]
    trajectory = []
    for index in range(max_iterations):
        recovered, weights = recover_configurations(
            matrix,
            probabilities,
            occupancies,
            na,
            nb,
            rand_seed=recovery_seed + index,
        )
        weights = np.asarray(weights, dtype=float)
        if cap and len(recovered) > cap:
            # Stable ordering makes ties deterministic.
            keep = np.argsort(weights, kind="stable")[-cap:]
            recovered = recovered[keep]
            weights = weights[keep]
            weights /= weights.sum()
        energy, _, occupancies, spin_sq = solve_fermion(
            recovered,
            system["h1e"],
            system["eri"],
            open_shell=True,
            spin_sq=0.0,
        )
        norb = system["norb"]
        beta = recovered[:, :norb]
        alpha = recovered[:, norb:]
        n_alpha = len(np.unique(alpha, axis=0))
        n_beta = len(np.unique(beta, axis=0))
        total_energy = float(energy + system["ecore"])
        trajectory.append(
            {
                "iteration": index + 1,
                "energy_Ha": total_energy,
                "error_mHa": float((total_energy - system["e_fci"]) * 1000),
                "spin_squared": float(spin_sq),
                "joint_determinants": int(len(recovered)),
                "unique_alpha_strings": int(n_alpha),
                "unique_beta_strings": int(n_beta),
                "alpha_beta_cartesian_dimension": int(n_alpha * n_beta),
                "effective_support": effective_support(weights),
            }
        )
    return trajectory


def discover_samples(args: argparse.Namespace) -> tuple[list[dict], list[dict]]:
    records = []
    sources = []
    requested = set(args.tuning_seeds) | set(args.validation_seeds)
    for source_arg in args.source_dirs:
        source = source_arg.expanduser().resolve()
        manifest_path = source / "MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if len(manifest["sizes"]) != 1 or len(manifest["candidates"]) != 1:
            raise ValueError(f"Expected one frozen candidate in {source}")
        size = manifest["sizes"][0]
        candidate_files = list((source / "candidates").glob("*.json"))
        if len(candidate_files) != 1:
            raise ValueError(f"Expected one candidate file in {source}")
        candidate = json.loads(candidate_files[0].read_text(encoding="utf-8"))
        max_shots = max(spec["shots"] for spec in manifest["evaluations"])
        available_shots = sorted({spec["shots"] for spec in manifest["evaluations"]})
        for sampling_seed in sorted(requested):
            sample_id = stable_id(
                {
                    "candidate_id": candidate["candidate_id"],
                    "sampling_seed": sampling_seed,
                    "max_shots": max_shots,
                    "noise": manifest["noise"],
                }
            )
            sample_path = source / "samples" / f"{sample_id}.npz"
            if not sample_path.is_file():
                raise FileNotFoundError(
                    f"Missing cached sample for {size}, seed {sampling_seed}: "
                    f"{sample_path}"
                )
            records.append(
                {
                    "size": size,
                    "candidate": candidate,
                    "sampling_seed": sampling_seed,
                    "available_shots": available_shots,
                    "sample_path": sample_path,
                    "sample_sha256": file_sha256(sample_path),
                }
            )
        sources.append(
            {
                "size": size,
                "source_dir": str(source),
                "manifest_sha256": file_sha256(manifest_path),
                "candidate": candidate,
                "available_shots": available_shots,
                "noise": manifest["noise"],
            }
        )
    if len({record["size"] for record in records}) != len(args.source_dirs):
        raise ValueError("Each source directory must represent a different size")
    return records, sources


def aggregate(rows: list[dict], split_seeds: set[int]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        if row["sampling_seed"] not in split_seeds:
            continue
        key = (
            row["initialization"],
            row["cap"],
            row["iteration"],
        )
        groups[key].append(row)
    result = []
    for (initialization, cap, iteration), members in groups.items():
        errors = np.asarray([row["recovery"]["error_mHa"] for row in members])
        result.append(
            {
                "initialization": initialization,
                "cap": cap,
                "iteration": iteration,
                "observations": len(members),
                "mean_error_mHa": float(errors.mean()),
                "std_error_mHa": float(errors.std()),
                "worst_error_mHa": float(errors.max()),
                "mean_absolute_error_mHa": float(np.abs(errors).mean()),
            }
        )
    return sorted(
        result,
        key=lambda row: (
            row["mean_absolute_error_mHa"],
            row["worst_error_mHa"],
            row["iteration"],
            row["cap"] or 10**12,
            row["initialization"],
        ),
    )


def write_summary(payload: dict, path: Path) -> None:
    chosen = payload["selected_policy"]
    selected_rows = [
        row
        for row in payload["all_rows"]
        if all(row[key] == value for key, value in chosen.items())
    ]
    condition_groups = defaultdict(list)
    for row in selected_rows:
        condition_groups[(row["size"], row["shots"])].append(row)
    lines = [
        "# Cached N2 S-CORE recovery-policy study",
        "",
        f"Generated UTC: `{payload['generated_utc']}`",
        "",
        "No new sampling was performed. Sampling seeds 1–2 were used for tuning, "
        "and seed 3 was held out for validation.",
        "",
        "## Predeclared policy",
        "",
        f"- initialization: `{chosen['initialization']}`",
        f"- recovery iterations: `{chosen['iteration']}`",
        f"- deterministic joint-determinant cap: `{chosen['cap'] or 'none'}`",
        f"- base recovery seed: `{payload['recovery_seed']}` "
        "(iteration seed = base + iteration index)",
        "",
        "This single policy applies to both sizes and all shot counts. The selected "
        "policy minimizes mean absolute energy error on the tuning split only.",
        "",
        "## Held-out validation",
        "",
        "| Size | Shots | Seed | Error (mHa) | Postselection (mHa) | Joint dets | "
        "Unique α/β | Cartesian α×β envelope |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in payload["validation_rows"]:
        rec = row["recovery"]
        diag = row["diagnostics"]
        lines.append(
            f"| {row['size']} | {row['shots']} | {row['sampling_seed']} | "
            f"{rec['error_mHa']:.3f} | {row['postselection_error_mHa']:.3f} | "
            f"{rec['joint_determinants']} | {rec['unique_alpha_strings']}/"
            f"{rec['unique_beta_strings']} | "
            f"{rec['alpha_beta_cartesian_dimension']} |"
        )
    lines += [
        "",
        "The solver diagonalizes the listed joint determinants. The α×β value is "
        "the exact Cartesian envelope implied by the unique spin strings; it is "
        "reported for resource accounting and is not mislabeled as the solver's "
        "joint-subspace dimension.",
        "",
        "## Frozen-policy statistics across all three seeds",
        "",
        "| Size | Shots | Mean ± population SD (mHa) | Worst (mHa) | Seeds |",
        "|---|---:|---:|---:|---|",
    ]
    for (size, shots), members in sorted(condition_groups.items()):
        errors = np.asarray([row["recovery"]["error_mHa"] for row in members])
        seeds = ",".join(str(row["sampling_seed"]) for row in members)
        lines.append(
            f"| {size} | {shots} | {errors.mean():.3f} ± {errors.std():.3f} | "
            f"{errors.max():.3f} | {seeds} |"
        )
    lines += [
        "",
        "## Split statistics",
        "",
    ]
    for name in ("tuning_selected_statistics", "validation_selected_statistics"):
        stats = payload[name]
        lines.append(
            f"- {name}: mean `{stats['mean_error_mHa']:.3f}` mHa, "
            f"standard deviation `{stats['std_error_mHa']:.3f}` mHa, "
            f"worst `{stats['worst_error_mHa']:.3f}` mHa over "
            f"`{stats['observations']}` observations"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    validate_args(args)
    analysis_dir = args.analysis_dir.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve()
    records, sources = discover_samples(args)
    systems = {
        size: load_system(analysis_dir / f"n2_{size}.npz")
        for size in sorted({record["size"] for record in records})
    }
    rows = []
    max_iterations = max(args.iterations)
    for record in records:
        system = systems[record["size"]]
        with np.load(record["sample_path"], allow_pickle=False) as archive:
            noisy = archive["noisy"]
        for shots_count in record["available_shots"]:
            shots = noisy[:shots_count]
            diagnostics = shot_diagnostics(shots, system)
            post_energy, _ = postselect_energy(shots, system)
            for initialization in args.initializations:
                for cap in args.caps:
                    trajectory = recover_trajectory(
                        shots,
                        system,
                        initialization=initialization,
                        cap=cap,
                        recovery_seed=args.recovery_seed,
                        max_iterations=max_iterations,
                    )
                    for step in trajectory:
                        if step["iteration"] not in args.iterations:
                            continue
                        rows.append(
                            {
                                "size": record["size"],
                                "reps": record["candidate"]["reps"],
                                "two_qubit_gates": record["candidate"][
                                    "two_qubit_gates"
                                ],
                                "sampling_seed": record["sampling_seed"],
                                "shots": shots_count,
                                "sample_path": str(record["sample_path"]),
                                "sample_sha256": record["sample_sha256"],
                                "initialization": initialization,
                                "cap": cap,
                                "iteration": step["iteration"],
                                "diagnostics": diagnostics,
                                "postselection_error_mHa": float(
                                    (post_energy - system["e_fci"]) * 1000
                                ),
                                "recovery": step,
                            }
                        )
            print(
                f"{record['size']} seed={record['sampling_seed']} shots={shots_count} "
                "complete",
                flush=True,
            )
    tuning = aggregate(rows, set(args.tuning_seeds))
    validation = aggregate(rows, set(args.validation_seeds))
    if not tuning:
        raise RuntimeError("Tuning split produced no rows")
    selected = {
        key: tuning[0][key] for key in ("initialization", "cap", "iteration")
    }

    def policy_match(row: dict) -> bool:
        return all(row[key] == value for key, value in selected.items())

    selected_tuning = next(row for row in tuning if policy_match(row))
    selected_validation = next(row for row in validation if policy_match(row))
    validation_rows = [
        row
        for row in rows
        if row["sampling_seed"] in set(args.validation_seeds) and policy_match(row)
    ]
    payload = {
        "schema_version": 1,
        "generated_utc": utc_now(),
        "driver_sha256": file_sha256(Path(__file__).resolve()),
        "analysis_dir": str(analysis_dir),
        "sources": sources,
        "no_new_sampling": True,
        "split": {
            "tuning_sampling_seeds": sorted(set(args.tuning_seeds)),
            "validation_sampling_seeds": sorted(set(args.validation_seeds)),
            "selection_metric": "mean absolute energy error across both sizes and all shot prefixes",
        },
        "grid": {
            "iterations": args.iterations,
            "initializations": args.initializations,
            "caps": args.caps,
        },
        "recovery_seed": args.recovery_seed,
        "selected_policy": selected,
        "tuning_selected_statistics": selected_tuning,
        "validation_selected_statistics": selected_validation,
        "tuning_policy_ranking": tuning,
        "validation_policy_ranking_for_audit_only": validation,
        "validation_rows": sorted(
            validation_rows, key=lambda row: (row["size"], row["shots"])
        ),
        "all_rows": rows,
    }
    atomic_write_json(out_dir / "RECOVERY_POLICY_RESULTS.json", payload)
    write_summary(payload, out_dir / "RECOVERY_POLICY_SUMMARY.md")
    print(json.dumps({"selected_policy": selected}, indent=2))
    print(f"Results: {out_dir / 'RECOVERY_POLICY_RESULTS.json'}")


if __name__ == "__main__":
    main()
