"""Run and persist the pinned official TrimCI tutorial reproduction.

This script is intentionally an HPC execution script.  It uses the official
TrimCI package installed from the pinned upstream commit and writes a complete
artifact set, rather than treating a printed energy as the result.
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
REFERENCE_LABEL = "official_4_site_hubbard_ring_u4_t1"
WORKFLOW_LABEL = "FULL_COO"
DOCUMENTED_TARGET_EH = -2.1027484
TARGET_TOLERANCE_EH = 1.0e-6


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def git_commit(path: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def input_arrays() -> tuple[np.ndarray, np.ndarray, int, float]:
    """Exact arrays from the official ground_state tutorial Mode B example."""
    n = 4
    h1 = np.zeros((n, n), dtype=np.float64)
    eri = np.zeros((n, n, n, n), dtype=np.float64)
    for i in range(n):
        j = (i + 1) % n
        h1[i, j] = h1[j, i] = -1.0
        eri[i, i, i, i] = 4.0
    return h1, eri, 4, 0.0


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--upstream-dir",
        type=Path,
        default=Path("/home/hclau/quantum_chem/upstream/TrimCI-438dafd"),
    )
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)

    h1, eri, n_elec, e_nuc = input_arrays()
    input_meta = {
        "reference_label": REFERENCE_LABEL,
        "source": "TrimCI upstream tutorials/ground_state_tutorial.html Mode B",
        "n_orb": 4,
        "n_elec": n_elec,
        "ms2": 0,
        "e_nuc": e_nuc,
        "h1": h1.tolist(),
        "eri_nonzero": [
            {"indices": [i, i, i, i], "value": float(eri[i, i, i, i])}
            for i in range(4)
        ],
    }
    write_json(out / "HUBBARD_RING_INPUT.json", input_meta)
    np.save(out / "h1_input.npy", h1)
    np.save(out / "eri_input.npy", eri)

    import trimci

    if getattr(trimci, "__version__", None) != "0.2.0":
        raise RuntimeError(f"unexpected TrimCI version: {trimci.__version__}")

    # Config defaults are retained except for the documented reproducibility
    # seed and an explicit persistent work directory.  In particular, both
    # expansion phases and PT2 remain enabled.
    config = trimci.Config(seed=42, work_dir=str(work))
    config_dict = config.__dict__.copy()
    write_json(out / "config.json", config_dict)

    started = time.time()
    started_iso = datetime.now(timezone.utc).isoformat()
    usage_before = resource.getrusage(resource.RUSAGE_SELF)
    result = trimci.ground_state((h1, eri, n_elec, e_nuc), n_dets=30, config=config)
    elapsed = time.time() - started
    usage_after = resource.getrusage(resource.RUSAGE_SELF)

    cfg = result.diagnostics.config
    if WORKFLOW_LABEL == "FULL_COO" and (not cfg.enable_phase1 or not cfg.enable_phase2):
        raise RuntimeError("FULL_COO invariant violated: Phase 1 or Phase 2 disabled")

    wf = result.wavefunction
    np.savez_compressed(
        out / "determinants.npz",
        alpha_bits=wf.alpha_bits,
        beta_bits=wf.beta_bits,
    )
    np.save(out / "coefficients.npy", wf.coefficients)
    result.save_npz(str(out / "wavefunction.npz"))
    result.save_json(str(out / "result.json"))

    if result.orbital_rotation is not None:
        np.save(out / "orbital_rotation.npy", result.orbital_rotation)
    if result.final_h1 is not None:
        np.save(out / "final_h1.npy", result.final_h1)
    if result.final_eri is not None:
        np.save(out / "final_eri.npy", result.final_eri)

    summary = {
        "reference_label": REFERENCE_LABEL,
        "workflow_label": WORKFLOW_LABEL,
        "upstream_commit": UPSTREAM_COMMIT,
        "trimci_version": trimci.__version__,
        "reported_energy_eh": float(result.energy),
        "documented_target_eh": DOCUMENTED_TARGET_EH,
        "energy_error_eh": float(result.energy - DOCUMENTED_TARGET_EH),
        "target_tolerance_eh": TARGET_TOLERANCE_EH,
        "energy_gate": "PASS"
        if abs(result.energy - DOCUMENTED_TARGET_EH) <= TARGET_TOLERANCE_EH
        else "UPSTREAM_REPRODUCTION_FAILED",
        "n_dets_requested": 30,
        "n_dets_final": int(result.n_dets),
        "n_fci": result.diagnostics.n_fci,
        "n_alpha": int(np.unpackbits(wf.alpha_bits[0].view(np.uint8), bitorder="little").sum()),
        "n_beta": int(np.unpackbits(wf.beta_bits[0].view(np.uint8), bitorder="little").sum()),
        "phase1_enabled": bool(cfg.enable_phase1),
        "phase2_enabled": bool(cfg.enable_phase2),
        "phase0_wall_s": float(result.diagnostics.wall_phase0),
        "expansion_wall_s": float(result.diagnostics.wall_expansion),
        "total_wall_s_wallclock": elapsed,
        "maxrss_kb_delta": int(max(0, usage_after.ru_maxrss - usage_before.ru_maxrss)),
        "checkpoint_dir": result.diagnostics.checkpoint_dir,
        "orbopt_dir": result.diagnostics.orbopt_dir,
    }
    write_json(out / "summary.json", summary)

    environment = {
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "pid": os.getpid(),
        "cwd": str(Path.cwd()),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "upstream_dir": str(args.upstream_dir.resolve()),
        "upstream_git_commit": git_commit(args.upstream_dir.resolve()),
        "execution_git_commit": git_commit(Path.cwd()),
        "trimci_file": str(Path(trimci.__file__).resolve()),
    }
    write_json(out / "environment.json", environment)

    write_json(out / "RUN_MANIFEST.json", {
        "status": summary["energy_gate"],
        "scientific_question": (
            "Does the pinned official TrimCI three-phase workflow reproduce "
            "the upstream tutorial Hubbard-ring reference?"
        ),
        "reference_label": REFERENCE_LABEL,
        "workflow_label": WORKFLOW_LABEL,
        "upstream_commit": UPSTREAM_COMMIT,
        "execution_git_commit": environment["execution_git_commit"],
        "started_utc": started_iso,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_time_s": elapsed,
        "seed": 42,
        "threads": {
            "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
            "mkl_num_threads": os.environ.get("MKL_NUM_THREADS"),
            "openblas_num_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
        },
        "phase1_enabled": bool(cfg.enable_phase1),
        "phase2_enabled": bool(cfg.enable_phase2),
        "reported_energy_eh": float(result.energy),
        "documented_target_eh": DOCUMENTED_TARGET_EH,
        "energy_error_eh": float(result.energy - DOCUMENTED_TARGET_EH),
        "maxrss_kb_delta": int(max(0, usage_after.ru_maxrss - usage_before.ru_maxrss)),
        "required_artifacts": [
            "config.json", "result.json", "determinants.npz", "coefficients.npy",
            "wavefunction.npz", "orbital_rotation.npy", "environment.json",
            "SHA256SUMS.txt",
        ],
    })

    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")
    (out / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(p)}  {p.relative_to(out).as_posix()}\n" for p in files),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if summary["energy_gate"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
