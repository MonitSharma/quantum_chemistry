"""Run reproducible DMRG benchmarks for Anderson and [4Fe-4S].

The script supports smoke, laptop, and HPC schedules; multiple seeds and orbital
orderings; safe resume from block2 scratch MPS files; reverse-schedule energy
extrapolation; and optional wavefunction diagnostics.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from dmrg import atomic_write_json, run_dmrg


@dataclass(frozen=True)
class BenchmarkSpec:
    name: str
    filename: str
    bond_dimensions: tuple[int, ...]
    reverse_bond_dimensions: tuple[int, ...]
    stack_memory_gb: float


def parse_csv_ints(value: str) -> list[int]:
    try:
        parsed = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not parsed:
        raise argparse.ArgumentTypeError("At least one integer is required")
    return parsed


def parse_csv_strings(value: str) -> list[str]:
    parsed = [item.strip() for item in value.split(",") if item.strip()]
    if not parsed:
        raise argparse.ArgumentTypeError("At least one value is required")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--hamiltonian-root",
        type=Path,
        required=True,
        help="Directory containing the tracker FCIDUMP files",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results/classical_v2"),
    )
    parser.add_argument(
        "--profile",
        choices=("smoke", "laptop", "hpc"),
        default="laptop",
    )
    parser.add_argument(
        "--only",
        choices=("all", "anderson", "4fe4s", "2fe2s"),
        default="all",
    )
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--seeds", type=parse_csv_ints, default=[1234])
    parser.add_argument(
        "--orderings",
        type=parse_csv_strings,
        default=["fiedler"],
        help="Comma-separated subset of none,fiedler,gaopt",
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
    parser.add_argument("--no-resume", action="store_true")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Delete matching result/scratch directories before running",
    )
    parser.add_argument("--iprint", type=int, default=1)
    return parser.parse_args()


def setup_logging(results_dir: Path) -> logging.Logger:
    results_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(results_dir / "dmrg_benchmarks.log", mode="a"),
        ],
        force=True,
    )
    return logging.getLogger("dmrg_benchmarks")


def resolve_unique_file(root: Path, filename: str) -> Path:
    root = root.expanduser().resolve()
    direct = root / filename
    if direct.is_file():
        return direct.resolve()
    matches = sorted(path.resolve() for path in root.rglob(filename) if path.is_file())
    if not matches:
        raise FileNotFoundError(f"Could not find {filename!r} below {root}")
    if len(matches) > 1:
        rendered = "\n".join(f"  - {path}" for path in matches)
        raise RuntimeError(
            f"Multiple copies of {filename!r} were found. Use a narrower "
            f"--hamiltonian-root:\n{rendered}"
        )
    return matches[0]


def specs_for_profile(profile: str) -> dict[str, BenchmarkSpec]:
    if profile == "smoke":
        return {
            "2fe2s": BenchmarkSpec(
                name="2fe_2s_30e_20o",
                filename="2fe_2s_30e_20o.fcidump",
                bond_dimensions=(250, 500),
                reverse_bond_dimensions=(),
                stack_memory_gb=6.0,
            ),
            "anderson": BenchmarkSpec(
                name="anderson_impurity_model",
                filename="anderson_impurity_model_4i_28b_32e.fcidump",
                bond_dimensions=(250, 500),
                reverse_bond_dimensions=(),
                stack_memory_gb=6.0,
            ),
            "4fe4s": BenchmarkSpec(
                name="4fe_4s_54e_36o",
                filename="4fe_4s_54e_36o.fcidump",
                bond_dimensions=(250, 500),
                reverse_bond_dimensions=(),
                stack_memory_gb=7.0,
            ),
        }
    if profile == "laptop":
        return {
            "2fe2s": BenchmarkSpec(
                name="2fe_2s_30e_20o",
                filename="2fe_2s_30e_20o.fcidump",
                bond_dimensions=(500, 1000, 2000, 4000),
                reverse_bond_dimensions=(4000, 3000, 2000, 1000),
                stack_memory_gb=10.0,
            ),
            "anderson": BenchmarkSpec(
                name="anderson_impurity_model",
                filename="anderson_impurity_model_4i_28b_32e.fcidump",
                bond_dimensions=(250, 500, 1000, 2000),
                reverse_bond_dimensions=(2000, 1600, 1200, 800),
                stack_memory_gb=10.0,
            ),
            "4fe4s": BenchmarkSpec(
                name="4fe_4s_54e_36o",
                filename="4fe_4s_54e_36o.fcidump",
                bond_dimensions=(250, 500, 750, 1000),
                reverse_bond_dimensions=(1000, 800, 600),
                stack_memory_gb=10.0,
            ),
        }
    if profile == "hpc":
        return {
            "2fe2s": BenchmarkSpec(
                name="2fe_2s_30e_20o",
                filename="2fe_2s_30e_20o.fcidump",
                bond_dimensions=(500, 1000, 2000, 4000, 6000),
                reverse_bond_dimensions=(6000, 5000, 4000, 3000),
                stack_memory_gb=32.0,
            ),
            "anderson": BenchmarkSpec(
                name="anderson_impurity_model",
                filename="anderson_impurity_model_4i_28b_32e.fcidump",
                bond_dimensions=(500, 1000, 2000, 3000),
                reverse_bond_dimensions=(3000, 2500, 2000, 1500),
                stack_memory_gb=48.0,
            ),
            "4fe4s": BenchmarkSpec(
                name="4fe_4s_54e_36o",
                filename="4fe_4s_54e_36o.fcidump",
                bond_dimensions=(500, 1000, 1500, 2000, 3000),
                reverse_bond_dimensions=(3000, 2500, 2000, 1500),
                stack_memory_gb=96.0,
            ),
        }
    raise ValueError(f"Unknown profile: {profile}")


def selected_specs(specs: dict[str, BenchmarkSpec], only: str) -> Iterable[tuple[str, BenchmarkSpec]]:
    if only == "all":
        return specs.items()
    return [(only, specs[only])]


def clean_run(checkpoint: Path, scratch: Path) -> None:
    if checkpoint.exists():
        checkpoint.unlink()
    analysis = checkpoint.parent / f"{checkpoint.stem}_analysis"
    if analysis.exists():
        shutil.rmtree(analysis)
    if scratch.exists():
        shutil.rmtree(scratch)


def configure_threads(n_threads: int) -> None:
    if n_threads <= 0:
        raise ValueError("--threads must be positive")
    value = str(n_threads)
    os.environ["OMP_NUM_THREADS"] = value
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")


def main() -> int:
    args = parse_args()
    configure_threads(args.threads)
    results_dir = args.results_dir.expanduser().resolve()
    logger = setup_logging(results_dir)

    allowed_orderings = {"none", "fiedler", "gaopt"}
    invalid = [item for item in args.orderings if item.lower() not in allowed_orderings]
    if invalid:
        raise SystemExit(f"Invalid orbital ordering(s): {invalid}")

    specifications = specs_for_profile(args.profile)
    summary: dict[str, object] = {
        "schema_version": 2,
        "profile": args.profile,
        "started_unix": time.time(),
        "runs": [],
    }
    summary_path = results_dir / "dmrg_benchmark_summary.json"
    failures = 0

    for short_name, spec in selected_specs(specifications, args.only):
        try:
            fcidump = resolve_unique_file(args.hamiltonian_root, spec.filename)
        except Exception:
            logger.exception("Unable to resolve Hamiltonian for %s", spec.name)
            failures += 1
            continue

        for ordering in args.orderings:
            for seed in args.seeds:
                suffix = f"{args.profile}_{ordering}_seed{seed}"
                run_dir = results_dir / spec.name / suffix
                checkpoint = run_dir / "result.json"
                scratch = run_dir / "scratch"
                run_dir.mkdir(parents=True, exist_ok=True)

                if args.force:
                    clean_run(checkpoint, scratch)
                    run_dir.mkdir(parents=True, exist_ok=True)

                logger.info(
                    "Running %s | profile=%s ordering=%s seed=%d",
                    spec.name,
                    args.profile,
                    ordering,
                    seed,
                )
                try:
                    n_stable = 4 if short_name == "4fe4s" else 3
                    result = run_dmrg(
                        fcidump_path=fcidump,
                        instance=spec.name,
                        bond_dims=spec.bond_dimensions,
                        reverse_bond_dims=spec.reverse_bond_dimensions,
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
                        n_stable_sweeps=n_stable,
                        energy_tolerance=args.energy_tol,
                        final_davidson_threshold=args.davidson_tol,
                        early_davidson_threshold=args.early_davidson_tol,
                        stack_mem_gb=spec.stack_memory_gb,
                        resume=not args.no_resume,
                        skip_if_complete=not args.force,
                        compute_observables=args.compute_observables,
                        sample_csf_count=args.sample_csfs,
                        iprint=args.iprint,
                    )
                    entry = {
                        "benchmark": short_name,
                        "instance": spec.name,
                        "ordering": ordering,
                        "seed": seed,
                        "status": result.status,
                        "converged": result.converged,
                        "final_variational_energy": result.final_variational_energy,
                        "extrapolated_energy": (
                            result.extrapolation.energy_at_zero_discarded_weight
                            if result.extrapolation and result.extrapolation.accepted
                            else None
                        ),
                        "wall_time_s": result.wall_time_s,
                        "peak_rss_bytes": result.peak_rss_bytes,
                        "result_path": str(checkpoint),
                    }
                    cast_runs = summary["runs"]
                    assert isinstance(cast_runs, list)
                    cast_runs.append(entry)
                    if not result.converged:
                        failures += 1
                except Exception as exc:
                    logger.exception("DMRG run failed: %s", spec.name)
                    cast_runs = summary["runs"]
                    assert isinstance(cast_runs, list)
                    cast_runs.append(
                        {
                            "benchmark": short_name,
                            "instance": spec.name,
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

    summary["finished_unix"] = time.time()
    summary["n_failures"] = failures
    atomic_write_json(summary_path, summary)
    logger.info("Summary written to %s", summary_path)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
