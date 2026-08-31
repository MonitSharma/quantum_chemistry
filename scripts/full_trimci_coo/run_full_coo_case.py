"""Run one live-QAT FCIDUMP through the official full three-phase TrimCI API.

Scientific execution is intended for the HPC venv only.  The runner persists
the complete explicit state needed by the independent project-side replay.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


UPSTREAM_COMMIT = "438dafd51c1680a67cdcf85f2dd96497e004540a"
WORKFLOW_LABEL = "FULL_COO"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def git_commit(path: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def public_ground_state_split(n_dets: int) -> tuple[int, int, int]:
    """Match the pinned upstream ground_state() public API split exactly."""
    n = max(1, int(n_dets))
    if n < 10:
        return n, n, n
    p2 = n
    p0 = max(10, min(int(round(n ** 0.375)), 10_000))
    p1 = max(p0 * 3, min(int(round(n ** 0.75)), p2))
    return p0, min(p1, p2), p2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", required=True, type=Path)
    parser.add_argument("--n-dets", required=True, type=int)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--upstream-dir", type=Path, default=Path("/home/hclau/quantum_chem/upstream/TrimCI-438dafd"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--effort", type=float, default=0.4)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)

    import trimci

    if trimci.__version__ != "0.2.0":
        raise RuntimeError(f"unexpected TrimCI version: {trimci.__version__}")
    input_path = args.fcidump.resolve()
    input_hash = sha256(input_path)
    command = [str(item) for item in sys.argv]
    try:
        cpu_affinity = sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpu_affinity = None
    numa_policy = {
        "numactl": os.environ.get("NUMACTL_CMD"),
        "slurm_cpus_per_task": os.environ.get("SLURM_CPUS_PER_TASK"),
        "slurm_nodelist": os.environ.get("SLURM_JOB_NODELIST"),
    }
    p0, p1, p2 = public_ground_state_split(args.n_dets)
    num_runs = max(1, int(round(64 * max(0.05, args.effort))))
    # This is the pinned upstream ground_state() public schedule, made
    # deterministic by adding a seed. It keeps both expansion phases enabled.
    config = trimci.Config(
        seed=args.seed,
        work_dir=str(work),
        max_dets_phase0=p0,
        max_dets_phase1=p1,
        max_dets_phase2=p2,
        num_runs=num_runs,
        orbopt_cycles=5,
        orbopt_max_iter=100,
        tracking_dets=True,
        loaded_dets_randomness=0.1,
        pt2_only_last=True,
    )
    write_json(out / "config.json", config.__dict__)
    started = time.time()
    started_iso = datetime.now(timezone.utc).isoformat()
    before = resource.getrusage(resource.RUSAGE_SELF)
    result = trimci.ground_state(str(input_path), n_dets=args.n_dets, config=config)
    elapsed = time.time() - started
    after = resource.getrusage(resource.RUSAGE_SELF)

    cfg = result.diagnostics.config
    if WORKFLOW_LABEL == "FULL_COO" and (not cfg.enable_phase1 or not cfg.enable_phase2):
        raise RuntimeError("FULL_COO invariant violated: Phase 1 or Phase 2 disabled")
    wf = result.wavefunction
    np.savez_compressed(out / "determinants.npz", alpha_bits=wf.alpha_bits, beta_bits=wf.beta_bits)
    np.save(out / "coefficients.npy", wf.coefficients)
    result.save_npz(str(out / "wavefunction.npz"))
    result.save_json(str(out / "result.json"))
    if result.orbital_rotation is not None:
        np.save(out / "orbital_rotation.npy", result.orbital_rotation)
    if result.final_h1 is not None:
        np.save(out / "final_h1.npy", result.final_h1)
    if result.final_eri is not None:
        np.save(out / "final_eri.npy", result.final_eri)
    input_copy = out / "input.fcidump"
    input_copy.write_bytes(input_path.read_bytes())

    summary = {
        "workflow_label": WORKFLOW_LABEL,
        "case_label": args.label,
        "upstream_commit": UPSTREAM_COMMIT,
        "trimci_version": trimci.__version__,
        "fcidump_sha256": input_hash,
        "requested_n_dets": args.n_dets,
        "effort": args.effort,
        "public_schedule": {"max_dets_phase0": p0, "max_dets_phase1": p1, "max_dets_phase2": p2, "num_runs": num_runs, "orbopt_cycles": 5, "tracking_dets": True, "pt2_only_last": True},
        "actual_n_dets": int(result.n_dets),
        "n_fci": result.diagnostics.n_fci,
        "reported_energy_eh": float(result.energy),
        "energy_pt2_eh": None if result.energy_pt2 is None else float(result.energy_pt2),
        "phase1_enabled": bool(cfg.enable_phase1),
        "phase2_enabled": bool(cfg.enable_phase2),
        "phase0_wall_s": float(result.diagnostics.wall_phase0),
        "expansion_wall_s": float(result.diagnostics.wall_expansion),
        "wall_time_s": elapsed,
        "maxrss_kb_delta": int(max(0, after.ru_maxrss - before.ru_maxrss)),
        "checkpoint_dir": result.diagnostics.checkpoint_dir,
        "orbopt_dir": result.diagnostics.orbopt_dir,
    }
    write_json(out / "summary.json", summary)
    environment = {
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "cwd": str(Path.cwd()),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "mkl_num_threads": os.environ.get("MKL_NUM_THREADS"),
        "openblas_num_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
        "execution_git_commit": git_commit(Path.cwd()),
        "upstream_git_commit": git_commit(args.upstream_dir.resolve()),
        "trimci_file": str(Path(trimci.__file__).resolve()),
    }
    write_json(out / "environment.json", environment)
    write_json(out / "RUN_MANIFEST.json", {
        "status": "COMPLETED",
        "scientific_question": "Can the official full three-phase TrimCI/COO workflow reproduce this refreshed live-QAT input at the requested determinant scale?",
        "case_label": args.label,
        "workflow_label": WORKFLOW_LABEL,
        "fcidump_sha256": input_hash,
        "upstream_commit": UPSTREAM_COMMIT,
        "execution_git_commit": environment["execution_git_commit"],
        "pid": os.getpid(),
        "command": command,
        "started_utc": started_iso,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "seed": args.seed,
        "requested_n_dets": args.n_dets,
        "effort": args.effort,
        "public_schedule": {"max_dets_phase0": p0, "max_dets_phase1": p1, "max_dets_phase2": p2, "num_runs": num_runs, "orbopt_cycles": 5, "tracking_dets": True, "pt2_only_last": True},
        "actual_n_dets": int(result.n_dets),
        "wall_time_s": elapsed,
        "maxrss_kb_delta": int(max(0, after.ru_maxrss - before.ru_maxrss)),
        "phase1_enabled": bool(cfg.enable_phase1),
        "phase2_enabled": bool(cfg.enable_phase2),
        "cpu_affinity": cpu_affinity,
        "numa_policy": numa_policy,
        "worker_thread_environment": {
            "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
            "mkl_num_threads": os.environ.get("MKL_NUM_THREADS"),
            "openblas_num_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
        },
        "memory_assumptions": {"host_ram_gib_nominal": 503, "numa_node_ram_gib_nominal": 128},
        "output_path": str(out),
        "checkpoint_path": str(work),
        "log_path": str(out / "run.log"),
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    })
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")
    (out / "SHA256SUMS.txt").write_text("".join(f"{sha256(p)}  {p.relative_to(out).as_posix()}\n" for p in files), encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
