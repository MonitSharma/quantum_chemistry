"""Reproduce the historical bounded 2Fe Phase-0+OrbOpt mechanism.

This intentionally preserves the weekend configuration while persisting the
complete modern artifact set for independent replay and strict certification.
Run only in the pinned HPC TrimCI environment.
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


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit(path: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--upstream-dir", type=Path, default=Path("/home/hclau/quantum_chem/upstream/TrimCI-438dafd"))
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--effort", type=float, default=0.25)
    args = ap.parse_args()
    out = args.output_dir.resolve()
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    input_path = args.fcidump.resolve()
    input_hash = sha256(input_path)
    import trimci

    if trimci.__version__ != "0.2.0":
        raise RuntimeError(f"unexpected TrimCI version: {trimci.__version__}")
    config = trimci.Config(
        enable_phase1=False,
        enable_phase2=False,
        num_runs=1,
        n_cpu_workers=1,
        orbopt=True,
        orbopt_cycles=1,
        max_dets_phase0=50000,
        threshold=0.01,
        seed=args.seed,
        work_dir=str(work),
        phase0_overrides={
            "initial_dets_dict": {"reference": 1, "random": [1, 50000]},
            "initial_pool_size": 50000,
            "pool_core_ratio": 4,
            "num_groups": 4,
            "max_rounds": 2,
            "first_cycle_keep_size": 5,
            "max_final_dets": 50000,
            "num_runs": 1,
            "orbital_optimization": True,
        },
    )
    write_json(out / "config.json", config.__dict__)
    started = time.time()
    started_iso = datetime.now(timezone.utc).isoformat()
    before = resource.getrusage(resource.RUSAGE_SELF)
    result = trimci.ground_state(str(input_path), n_dets=50000, effort=args.effort, work_dir=str(work), config=config)
    elapsed = time.time() - started
    after = resource.getrusage(resource.RUSAGE_SELF)
    if result.diagnostics.config.enable_phase1 or result.diagnostics.config.enable_phase2:
        raise RuntimeError("2Fe OrbOpt reproduction invariant violated: expansion phases unexpectedly enabled")
    wf = result.wavefunction
    np.savez_compressed(out / "determinants.npz", alpha_bits=wf.alpha_bits, beta_bits=wf.beta_bits)
    np.save(out / "coefficients.npy", wf.coefficients)
    result.save_npz(str(out / "wavefunction.npz"))
    result.save_json(str(out / "result.json"))
    for name, value in (("orbital_rotation.npy", result.orbital_rotation), ("final_h1.npy", result.final_h1), ("final_eri.npy", result.final_eri)):
        if value is not None:
            np.save(out / name, value)
    (out / "input.fcidump").write_bytes(input_path.read_bytes())
    execution = git_commit(Path.cwd())
    summary = {
        "case_label": "2fe_phase0_orbopt_primary",
        "workflow_label": "PHASE0_ORBOPT_ONLY",
        "upstream_commit": UPSTREAM_COMMIT,
        "trimci_version": trimci.__version__,
        "fcidump_sha256": input_hash,
        "requested_n_dets": 50000,
        "effort": args.effort,
        "seed": args.seed,
        "actual_n_dets": int(result.n_dets),
        "reported_energy_eh": float(result.energy),
        "phase1_enabled": False,
        "phase2_enabled": False,
        "orbital_optimization": True,
        "phase0_wall_s": float(result.diagnostics.wall_phase0),
        "wall_time_s": elapsed,
        "maxrss_kb_delta": int(max(0, after.ru_maxrss - before.ru_maxrss)),
        "execution_git_commit": execution,
        "checkpoint_dir": result.diagnostics.checkpoint_dir,
        "orbopt_dir": result.diagnostics.orbopt_dir,
    }
    write_json(out / "summary.json", summary)
    write_json(out / "environment.json", {
        "python": sys.version, "python_executable": sys.executable, "platform": platform.platform(),
        "execution_git_commit": execution, "upstream_git_commit": git_commit(args.upstream_dir.resolve()),
        "trimci_file": str(Path(trimci.__file__).resolve()), "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "mkl_num_threads": os.environ.get("MKL_NUM_THREADS"),
    })
    write_json(out / "RUN_MANIFEST.json", {
        "status": "COMPLETED", "scientific_question": "Can the historical 2Fe Phase-0+OrbOpt mechanism be reproduced with complete modern artifacts?",
        "case_label": summary["case_label"], "command": sys.argv, "started_utc": started_iso,
        "finished_utc": datetime.now(timezone.utc).isoformat(), "execution_git_commit": execution,
        "input_fcidump_sha256": input_hash, "upstream_commit": UPSTREAM_COMMIT, "seed": args.seed,
        "requested_n_dets": 50000, "actual_n_dets": int(result.n_dets), "wall_time_s": elapsed,
        "checkpoint_path": str(work), "output_path": str(out),
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    })
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")
    (out / "SHA256SUMS.txt").write_text("".join(f"{sha256(p)}  {p.relative_to(out).as_posix()}\n" for p in files), encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
