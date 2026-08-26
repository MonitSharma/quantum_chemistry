"""Tight selected-space re-diagonalization for a frozen TrimCI result."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump
from scipy.linalg import eigh

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--label", required=True)
    ap.add_argument("--residual-target", type=float, default=1e-8)
    args = ap.parse_args()
    out = args.output_dir.resolve()
    log = out / "STRICT_REDIAL_LOG.txt"
    started = time.time()

    with log.open("w", encoding="utf-8") as fh:
        def say(message: str) -> None:
            fh.write(message + "\n")
            fh.flush()
            print(message, flush=True)

        result = json.loads((out / "result.json").read_text(encoding="utf-8"))
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        replay_path = out / "INDEPENDENT_REPLAY.json"
        replay = json.loads(replay_path.read_text(encoding="utf-8")) if replay_path.exists() else {}
        with np.load(out / "wavefunction.npz", allow_pickle=False) as data:
            alpha = np.asarray(data["alpha_bits"], dtype=np.uint64).reshape(-1)
            beta = np.asarray(data["beta_bits"], dtype=np.uint64).reshape(-1)
            coefficients = np.asarray(data["coefficients"], dtype=float)
        inp = fcidump.read(str(out / "input.fcidump"), verbose=0)
        h1 = np.load(out / "final_h1.npy")
        eri = np.load(out / "final_eri.npy")
        norb = int(result["wavefunction"]["n_orb"])
        dets = [Determinant(int(a), int(b)) for a, b in zip(alpha, beta)]
        sector = (dets[0].alpha.bit_count(), dets[0].beta.bit_count())
        basis_hash = hashlib.sha256(np.asarray([[d.alpha, d.beta] for d in dets], dtype=np.uint64).tobytes()).hexdigest()
        old_energy = float(result["energies"]["var"])
        old_norm = float(np.vdot(coefficients, coefficients).real)
        say(f"case={args.label}")
        say(f"basis_size={len(dets)} basis_hash={basis_hash}")
        old_residual = replay.get("residual_norm", summary.get("replay_residual_norm"))
        say(f"old_energy_eh={old_energy:.16f} old_residual={old_residual}")
        say(f"threads={os.environ.get('OMP_NUM_THREADS')} mkl_threads={os.environ.get('MKL_NUM_THREADS')}")
        say("building frozen projected Hamiltonian")
        H = build_hamiltonian_matrix(dets, norb, h1, eri, float(inp.get("ECORE", 0.0)), nelec=sector)
        say("diagonalizing with scipy.linalg.eigh(subset_by_index=[0,0], driver=evr)")
        values, vectors = eigh(H, subset_by_index=[0, 0], driver="evr", check_finite=False, overwrite_a=True)
        strict_energy = float(values[0])
        strict_coeff = np.asarray(vectors[:, 0], dtype=float)
        np.save(out / "strict_coefficients.npy", strict_coeff)
        strict_norm = float(np.vdot(strict_coeff, strict_coeff).real)
        residual = float(np.linalg.norm(H @ strict_coeff - strict_energy * strict_coeff))
        delta = strict_energy - old_energy
        wall = time.time() - started
        status = "PASS" if residual <= args.residual_target and delta <= 1e-8 else "FAIL_CLOSED"
        cert = {
            "status": status,
            "case_label": args.label,
            "source_result_dir": str(out),
            "execution_git_commit": git_commit(),
            "fcidump_sha256": sha256(out / "input.fcidump"),
            "basis_hash": basis_hash,
            "basis_size": len(dets),
            "sector": list(sector),
            "old_energy_eh": old_energy,
            "strict_energy_eh": strict_energy,
            "delta_strict_minus_old_eh": delta,
            "old_coefficient_norm": old_norm,
            "strict_coefficient_norm": strict_norm,
            "old_residual_norm": old_residual,
            "strict_residual_norm": residual,
            "residual_target": args.residual_target,
            "solver": "scipy.linalg.eigh(driver=evr, subset_by_index=[0,0])",
            "wall_seconds": wall,
            "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
            "mkl_num_threads": os.environ.get("MKL_NUM_THREADS"),
            "numpy_version": np.__version__,
        }
        (out / "STRICT_REDIAL_CERTIFICATE.json").write_text(json.dumps(cert, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        say(json.dumps(cert, sort_keys=True))
    return 0 if status == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())
