"""Profile compact streaming residual accumulation for a selected core."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from scripts.residual_phase2.streaming_residual_engine import accumulate_residual, peak_rss_kb


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--core-k", required=True, type=int)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    source = args.source_dir.resolve()
    payload = json.loads(args.core_json.read_text())
    row = next(item for item in payload["cores"] if int(item["k"]) == args.core_k)
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    core = [Determinant(int(d["alpha"]), int(d["beta"])) for d in row["determinants"]]
    ecore = float(inp.get("ECORE", 0.0))
    sector = (core[0].alpha.bit_count(), core[0].beta.bit_count())
    started = time.perf_counter()
    hcc = build_hamiltonian_matrix(core, h1.shape[0], h1, eri, ecore, nelec=sector)
    eigenvalues, eigenvectors = np.linalg.eigh(hcc)
    result = accumulate_residual(core, eigenvectors[:, 0], float(eigenvalues[0]), h1.shape[0], h1, eri, ecore)
    profile = {
        "status": "PASS",
        "core_k": args.core_k,
        "basis_size": len(core),
        "energy_eh": float(eigenvalues[0]),
        "candidate_count": int(len(result.candidate_keys)),
        "raw_connected": result.raw_connected,
        "streaming_wall_seconds": result.wall_seconds,
        "streaming_cpu_seconds": result.cpu_seconds,
        "total_wall_seconds": time.perf_counter() - started,
        "peak_rss_kb": peak_rss_kb(),
        "fcidump_sha256": hashlib.sha256((source / "input.fcidump").read_bytes()).hexdigest(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profile, indent=2) + "\n")
    print(json.dumps(profile, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
