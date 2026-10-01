"""Compute a reproducible N2 dissociation curve with block2 DMRG.

Each geometry receives its own complete result file, including sweep histories,
resource usage, input hashes, and optional reverse-schedule extrapolation.  The
curve summary records every seed/ordering run and separately identifies the best
converged variational energy at each bond length.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

from dmrg import atomic_write_json, run_dmrg


N2_PATTERN = re.compile(r"^n2_(?P<whole>\d+)-(?P<fraction>\d+)_14e_28o\.fcidump$")


@dataclass(frozen=True)
class CurveProfile:
    bond_dimensions: tuple[int, ...]
    reverse_bond_dimensions: tuple[int, ...]
    stack_memory_gb: float


def parse_csv_floats(value: str) -> list[float]:
    try:
        parsed = [float(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not parsed:
        raise argparse.ArgumentTypeError("At least one bond length is required")
    return parsed


def parse_csv_ints(value: str) -> list[int]:
    try:
        parsed = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not parsed:
        raise argparse.ArgumentTypeError("At least one seed is required")
    return parsed


def parse_csv_strings(value: str) -> list[str]:
    parsed = [item.strip() for item in value.split(",") if item.strip()]
    if not parsed:
        raise argparse.ArgumentTypeError("At least one ordering is required")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fcidump-dir",
        type=Path,
        required=True,
        help="Directory containing n2_*_14e_28o.fcidump files",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results/n2_curve_v2"),
    )
    parser.add_argument(
        "--profile",
        choices=(
            "smoke",
            "laptop",
            "high_accuracy",
            "overnight",
            "overnight_deep",
            "hpc_forward",
            "n2_production_v1",
        ),
        default="laptop",
    )
    parser.add_argument(
        "--bonds",
        type=parse_csv_floats,
        help="Optional comma-separated subset, e.g. 1.0,1.1,1.5",
    )
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--seeds", type=parse_csv_ints, default=[1234])
    parser.add_argument(
        "--orderings",
        type=parse_csv_strings,
        default=["fiedler"],
    )
    parser.add_argument("--point-group", default="c1")
    parser.add_argument("--min-sweeps", type=int, default=6)
    parser.add_argument("--max-sweeps", type=int, default=20)
    parser.add_argument("--zero-noise-sweeps", type=int, default=4)
    parser.add_argument("--energy-tol", type=float, default=1e-8)
    parser.add_argument("--davidson-tol", type=float, default=1e-9)
    parser.add_argument("--early-davidson-tol", type=float, default=1e-6)
    parser.add_argument("--compute-observables", action="store_true")
    parser.add_argument("--sample-csfs", type=int, default=0)
    parser.add_argument(
        "--post-run-replay",
        action="store_true",
        help="Automatically replay each retained checkpoint after its DMRG run",
    )
    parser.add_argument(
        "--max-rss-before-next-bond-gib",
        type=float,
        default=None,
        help=(
            "Checkpoint and return a partial result before the next bond "
            "dimension when measured peak RSS reaches this GiB limit"
        ),
    )
    parser.add_argument(
        "--continue-unconverged-top", action="store_true",
        help="Resume an unconverged completed top-M stage for one zero-noise sweep block",
    )
    parser.add_argument("--no-resume", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--allow-profile-override",
        action="store_true",
        help="Allow CLI values to override the frozen production profile",
    )
    parser.add_argument("--iprint", type=int, default=1)
    return parser.parse_args()


def profile_settings(name: str) -> CurveProfile:
    if name == "smoke":
        return CurveProfile((250, 500), (), 5.0)
    if name == "laptop":
        return CurveProfile((250, 500, 1000), (1000, 800, 600), 8.0)
    if name == "high_accuracy":
        return CurveProfile(
            (250, 500, 1000, 1500, 2000),
            (2000, 1600, 1200, 800),
            16.0,
        )
    # Overnight profiles, sized from measured 8-thread timings. Per-sweep cost
    # is strongly geometry-dependent: R=3.0 A runs ~1.6x slower than R=0.8 A at
    # equal M, because the stretched geometry is multireference and Davidson
    # works harder.
    #
    #   R=0.8 A:  53.9 s/sweep @ M=250, 207.0 @ M=500  (3.84x per doubling)
    #   R=3.0 A:  86.6 s/sweep @ M=250, 242.0 @ M=500  (2.79x per doubling)
    #
    # The 12 GB stack is deliberate headroom: peak RSS was 3.85 GB at M=500 and
    # M=1000 is unmeasured, and the box now has 25 GB (see docs/INFRA_STATE.md).
    #
    # The reverse schedule is dropped because dmrg.py spends a full
    # maximum_sweeps at *each* reverse bond dimension, which alone exceeds an
    # overnight budget; the forward stages still give three (M, DW, E) points to
    # extrapolate from, against the two we have today.
    if name == "overnight":
        # ~3.4-4.2 h per geometry at --max-sweeps 12, 8 threads.
        return CurveProfile((250, 500, 1000), (), 12.0)
    if name == "overnight_deep":
        # Single geometry only: M=1500 costs ~2x the M=1000 stage.
        return CurveProfile((250, 500, 1000, 1500), (), 12.0)
    if name == "hpc_forward":
        # Clean forward-only continuation package for a >=128 GiB HPC node.
        # It deliberately omits the costly reverse schedule; convergence of
        # the measured variational states is the primary gate.
        return CurveProfile((250, 500, 1000, 1500, 2000), (), 32.0)
    if name == "n2_production_v1":
        # Phase-2 production baseline: forward-only, measured on the HPC node,
        # with no blind high-M escalation before the representation and memory gates.
        return CurveProfile((250, 500, 1000, 1500, 2000), (), 32.0)
    raise ValueError(name)


def load_frozen_production_profile() -> dict[str, object]:
    path = Path(__file__).resolve().parents[2] / "research/n2/phase2/production/n2_production_v1.json"
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def profile_hash(profile: dict[str, object]) -> str:
    encoded = json.dumps(profile, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def enforce_production_profile(args: argparse.Namespace) -> dict[str, object] | None:
    if args.profile != "n2_production_v1":
        return None
    frozen = load_frozen_production_profile()
    sweeps = frozen["sweeps"]
    davidson = frozen["davidson"]
    rss_gate = frozen["rss_safety_gate"]
    expected = {
        "orderings": [str(frozen["orbital_ordering"])],
        "threads": int(frozen["threads"]),
        "seeds": [int(frozen["seed"])],
        "point_group": str(frozen["point_group"]),
        "min_sweeps": int(sweeps["minimum"]),
        "max_sweeps": int(sweeps["maximum"]),
        "zero_noise_sweeps": int(sweeps["zero_noise_sweeps"]),
        "energy_tol": float(davidson["energy_tolerance"]),
        "davidson_tol": float(davidson["final_threshold"]),
        "early_davidson_tol": float(davidson["early_threshold"]),
        "max_rss_before_next_bond_gib": float(rss_gate["launch_ceiling_gib"]),
    }
    conflicts = []
    for key, value in expected.items():
        actual = getattr(args, key)
        if isinstance(value, float):
            matches = abs(float(actual) - value) <= max(1e-15, abs(value) * 1e-12)
        else:
            matches = actual == value
        if not matches:
            conflicts.append(f"{key}: CLI={actual!r}, profile={value!r}")
    if conflicts and not args.allow_profile_override:
        raise SystemExit(
            "n2_production_v1 CLI conflicts with the frozen profile; "
            "use --allow-profile-override only for an explicitly non-production run:\n"
            + "\n".join(f"  - {item}" for item in conflicts)
        )
    for key, value in expected.items():
        setattr(args, key, value)
    return frozen


def setup_logging(results_dir: Path) -> logging.Logger:
    results_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(results_dir / "n2_curve.log", mode="a"),
        ],
        force=True,
    )
    return logging.getLogger("n2_curve")


def configure_threads(n_threads: int) -> None:
    if n_threads <= 0:
        raise ValueError("--threads must be positive")
    value = str(n_threads)
    os.environ["OMP_NUM_THREADS"] = value
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")


def parse_bond_length(path: Path) -> float:
    match = N2_PATTERN.match(path.name)
    if match is None:
        raise ValueError(f"Unexpected N2 filename: {path.name}")
    return float(f"{match.group('whole')}.{match.group('fraction')}")


def discover_points(directory: Path, selected: Optional[list[float]]) -> list[tuple[float, Path]]:
    root = directory.expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    points: dict[float, Path] = {}
    for path in root.glob("n2_*_14e_28o.fcidump"):
        try:
            bond = parse_bond_length(path)
        except ValueError:
            continue
        if bond in points:
            raise RuntimeError(f"Duplicate N2 FCIDUMP for R={bond}: {points[bond]} and {path}")
        points[bond] = path.resolve()

    if selected is not None:
        requested = {round(value, 10) for value in selected}
        missing = [value for value in selected if round(value, 10) not in points]
        if missing:
            raise FileNotFoundError(f"No FCIDUMP found for requested bond lengths: {missing}")
        points = {bond: path for bond, path in points.items() if round(bond, 10) in requested}

    if not points:
        raise FileNotFoundError(f"No N2 FCIDUMPs found in {root}")
    return sorted(points.items())


def clean_run(checkpoint: Path, scratch: Path) -> None:
    if checkpoint.exists():
        checkpoint.unlink()
    analysis = checkpoint.parent / f"{checkpoint.stem}_analysis"
    if analysis.exists():
        shutil.rmtree(analysis)
    if scratch.exists():
        shutil.rmtree(scratch)


def quadratic_minimum(points: list[tuple[float, float]]) -> Optional[dict[str, float]]:
    if len(points) < 3:
        return None
    ordered = sorted(points)
    energies = np.asarray([energy for _, energy in ordered])
    minimum_index = int(np.argmin(energies))
    if minimum_index == 0 or minimum_index == len(ordered) - 1:
        return None
    local = ordered[minimum_index - 1 : minimum_index + 2]
    x = np.asarray([item[0] for item in local], dtype=float)
    y = np.asarray([item[1] for item in local], dtype=float)
    a, b, c = np.polyfit(x, y, deg=2)
    if a <= 0.0:
        return None
    r_min = -b / (2.0 * a)
    e_min = a * r_min * r_min + b * r_min + c
    return {
        "bond_length_angstrom": float(r_min),
        "energy_hartree": float(e_min),
        "fit_points": [float(value) for value in x],
    }


def write_curve_csv(path: Path, rows: Iterable[dict[str, object]]) -> None:
    rows = list(rows)
    fields = [
        "bond_length_angstrom",
        "best_variational_energy",
        "best_extrapolated_energy",
        "ordering",
        "seed",
        "converged",
        "is_bound_only",
        "wall_time_s",
        "peak_rss_bytes",
        "result_path",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fields})
    os.replace(temporary, path)


def main() -> int:
    args = parse_args()
    frozen_profile = enforce_production_profile(args)
    configure_threads(args.threads)
    results_dir = args.results_dir.expanduser().resolve()
    logger = setup_logging(results_dir)
    profile = profile_settings(args.profile)
    frozen_profile_sha = profile_hash(frozen_profile) if frozen_profile else None
    if frozen_profile is not None:
        profile = CurveProfile(
            tuple(int(value) for value in frozen_profile["bond_dimension_schedule"]),
            tuple(int(value) for value in frozen_profile["reverse_schedule"]),
            float(frozen_profile["stack_memory_gib"]),
        )

    allowed_orderings = {"none", "fiedler", "gaopt"}
    invalid = [item for item in args.orderings if item.lower() not in allowed_orderings]
    if invalid:
        raise SystemExit(f"Invalid orbital ordering(s): {invalid}")

    points = discover_points(args.fcidump_dir, args.bonds)
    logger.info("N2 bond lengths: %s", [bond for bond, _ in points])

    summary: dict[str, object] = {
        "schema_version": 2,
        "instance": "n2_14e_28o_ccpvdz",
        "profile": args.profile,
        "profile_sha256": profile_hash(frozen_profile) if frozen_profile else None,
        "started_unix": time.time(),
        "runs": [],
        "best_curve": [],
    }
    summary_path = results_dir / "n2_dissociation_curve_v2.json"
    failures = 0

    for bond, fcidump in points:
        for ordering in args.orderings:
            for seed in args.seeds:
                bond_label = f"R{bond:.4f}".replace(".", "p")
                run_dir = results_dir / bond_label / f"{ordering}_seed{seed}"
                checkpoint = run_dir / "result.json"
                scratch = run_dir / "scratch"
                run_dir.mkdir(parents=True, exist_ok=True)
                if args.force:
                    clean_run(checkpoint, scratch)
                    run_dir.mkdir(parents=True, exist_ok=True)

                logger.info("N2 R=%.4f A | ordering=%s seed=%d", bond, ordering, seed)
                try:
                    result = run_dmrg(
                        fcidump_path=fcidump,
                        instance=f"n2_R_{bond:.4f}",
                        bond_dims=profile.bond_dimensions,
                        reverse_bond_dims=profile.reverse_bond_dimensions,
                        symm="SU2",
                        point_group=args.point_group,
                        reorder=ordering,
                        n_threads=args.threads,
                        scratch=scratch,
                        checkpoint_path=checkpoint,
                        seed=seed,
                        minimum_sweeps=args.min_sweeps,
                        maximum_sweeps=args.max_sweeps,
                        zero_noise_sweeps=args.zero_noise_sweeps,
                        energy_tolerance=args.energy_tol,
                        final_davidson_threshold=args.davidson_tol,
                        early_davidson_threshold=args.early_davidson_tol,
                        stack_mem_gb=profile.stack_memory_gb,
                        max_peak_rss_gib_before_next_stage=(
                            args.max_rss_before_next_bond_gib
                        ),
                        experiment_profile_sha256=frozen_profile_sha,
                        resume=not args.no_resume,
                        skip_if_complete=not args.force,
                        continue_unconverged_top=args.continue_unconverged_top,
                        compute_observables=args.compute_observables,
                        sample_csf_count=args.sample_csfs,
                        iprint=args.iprint,
                    )
                    if args.post_run_replay and result.completed_bond_dimensions:
                        replay_dir = run_dir / "retained_checkpoint_replay"
                        replay = subprocess.run(
                            [
                                sys.executable,
                                str(Path(__file__).resolve().with_name("run_n2_analysis.py")),
                                "--results-dir", str(run_dir),
                                "--replay-only",
                                "--out-dir", str(replay_dir),
                            ],
                            check=False,
                            capture_output=True,
                            text=True,
                        )
                        if replay.returncode != 0:
                            result.warnings.append(
                                f"post-run retained-checkpoint replay failed (exit {replay.returncode})"
                            )
                        else:
                            replay_report_path = replay_dir / "REPLAY_REPORT.json"
                            result.analysis_files["retained_checkpoint_replay"] = str(
                                replay_report_path
                            )
                            try:
                                with replay_report_path.open(encoding="utf-8") as handle:
                                    replay_report = json.load(handle)
                                result.replayed_checkpoint_energy = replay_report.get(
                                    "replayed_checkpoint_energy"
                                )
                                result.replay_tolerance_eh = replay_report.get(
                                    "replay_tolerance_eh"
                                )
                                result.energy_match = replay_report.get("energy_match")
                            except (OSError, json.JSONDecodeError) as exc:
                                result.warnings.append(
                                    f"could not load post-run replay metadata ({exc!r})"
                                )
                        result.save(checkpoint)
                    entry = {
                        "bond_length_angstrom": bond,
                        "ordering": ordering,
                        "seed": seed,
                        "status": result.status,
                        "converged": result.converged,
                        "final_variational_energy": result.final_variational_energy,
                        "latest_variational_energy": result.latest_variational_energy,
                        "persisted_checkpoint_energy": result.persisted_checkpoint_energy,
                        "replayed_checkpoint_energy": result.replayed_checkpoint_energy,
                        "replay_tolerance_eh": result.replay_tolerance_eh,
                        "energy_match": result.energy_match,
                        "optimization_converged": result.optimization_converged,
                        "representation_converged": result.representation_converged,
                        "git_sha": result.git_sha,
                        "config_hash": result.config_hash,
                        "extrapolated_energy": (
                            result.extrapolation.energy_at_zero_discarded_weight
                            if result.extrapolation and result.extrapolation.accepted
                            else None
                        ),
                        "extrapolation_uncertainty": (
                            result.extrapolation.uncertainty
                            if result.extrapolation and result.extrapolation.accepted
                            else None
                        ),
                        "wall_time_s": result.wall_time_s,
                        "peak_rss_bytes": result.peak_rss_bytes,
                        "result_path": str(checkpoint),
                    }
                    runs = summary["runs"]
                    assert isinstance(runs, list)
                    runs.append(entry)
                    if not result.converged or (args.post_run_replay and result.energy_match is not True):
                        failures += 1
                except Exception as exc:
                    logger.exception("N2 calculation failed at R=%.4f", bond)
                    runs = summary["runs"]
                    assert isinstance(runs, list)
                    runs.append(
                        {
                            "bond_length_angstrom": bond,
                            "ordering": ordering,
                            "seed": seed,
                            "status": "failed",
                            "error": str(exc),
                            "result_path": str(checkpoint),
                        }
                    )
                    failures += 1
                finally:
                    atomic_write_json(summary_path, summary)

    runs = summary["runs"]
    assert isinstance(runs, list)
    best_rows: list[dict[str, object]] = []
    for bond, _ in points:
        candidates = [
            row
            for row in runs
            if row.get("bond_length_angstrom") == bond
            and row.get("converged") is True
            and row.get("final_variational_energy") is not None
        ]
        if not candidates:
            logger.warning(
                "No converged calculation found for N2 at R=%.4f A. "
                "Falling back to latest_variational_energy (unconverged bound).",
                bond,
            )
            all_for_bond = [
                row
                for row in runs
                if row.get("bond_length_angstrom") == bond
                and row.get("latest_variational_energy") is not None
            ]
            if not all_for_bond:
                continue
            best = min(all_for_bond, key=lambda row: float(row["latest_variational_energy"]))
            is_converged = False
            best_energy = float(best["latest_variational_energy"])
        else:
            best = min(candidates, key=lambda row: float(row["final_variational_energy"]))
            is_converged = True
            best_energy = float(best["final_variational_energy"])

        best_rows.append(
            {
                "bond_length_angstrom": bond,
                "best_variational_energy": best_energy,
                "best_extrapolated_energy": best.get("extrapolated_energy"),
                "ordering": best["ordering"],
                "seed": best["seed"],
                "converged": is_converged,
                "is_bound_only": not is_converged,
                "wall_time_s": best["wall_time_s"],
                "peak_rss_bytes": best["peak_rss_bytes"],
                "result_path": best["result_path"],
            }
        )

    summary["best_curve"] = best_rows
    has_unconverged = any(bool(row.get("is_bound_only")) for row in best_rows)
    summary["contains_unconverged_points"] = has_unconverged

    curve_points = [
        (float(row["bond_length_angstrom"]), float(row["best_variational_energy"]))
        for row in best_rows
    ]
    if curve_points:
        grid_minimum = min(curve_points, key=lambda pair: pair[1])
        summary["grid_minimum"] = {
            "bond_length_angstrom": grid_minimum[0],
            "energy_hartree": grid_minimum[1],
        }
        if has_unconverged:
            logger.warning(
                "N2 curve contains unconverged (bound-only) points; "
                "setting quadratic_minimum and dissociation difference to None."
            )
            summary["quadratic_minimum"] = None
            summary["finite_grid_dissociation_difference_hartree"] = None
        else:
            summary["quadratic_minimum"] = quadratic_minimum(curve_points)
            largest_r = max(curve_points, key=lambda pair: pair[0])
            summary["finite_grid_dissociation_difference_hartree"] = (
                largest_r[1] - grid_minimum[1]
            )

    summary["finished_unix"] = time.time()
    summary["n_failures"] = failures
    atomic_write_json(summary_path, summary)
    write_curve_csv(results_dir / "n2_dissociation_curve_v2.csv", best_rows)
    logger.info("Curve summary written to %s", summary_path)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
