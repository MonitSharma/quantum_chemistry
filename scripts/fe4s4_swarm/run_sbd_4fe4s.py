"""Milestone 2c: Scale [4Fe-4S] selected-space diagonalization to d = 10^7 - 10^8 using RIKEN SBD on SMU.

Takes a rotated spatial-orbital FCIDUMP (e.g. COO or P2b split-NO) and a persisted `FastUHF` PT2 state
at K = 1024 or 2048, grows the alpha=beta string list via fast Numba PT2 selection to K = 3200 (d=1.02e7),
K = 5000 (d=2.50e7), and optionally K = 10000 (d=1.00e8), writes SBD `adets_K.txt` files, and invokes
RIKEN's compiled C++ MPI SBD solver (`/home/hclau/sbd_validation/sbd/.../diag`) with explicit NUMA
binding, wall-time/RSS accounting, and `--savename` state retention.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from uhf_sci import UHFHam  # noqa: E402
from fast_uhf import FastUHF, fast_pt2_select, singles_doubles  # noqa: E402

NORB, NA, NB = 36, 27, 27
SBD_ROOT = Path("/home/hclau/sbd_validation")
SBD_BIN = SBD_ROOT / "sbd/apps/chemistry_tpb_selected_basis_diagonalization/diag"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_adets(path: Path, strings: np.ndarray, norb: int = NORB) -> str:
    """Write SBD bitstring file: MSB first (rightmost character = orbital 0), one per line."""
    arr = np.sort(np.unique(np.asarray(strings, dtype=np.int64)))
    lines = [format(int(s), f"0{norb}b") for s in arr]
    assert all(l.count("1") == NA for l in lines), "Electron count mismatch in adets!"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return sha256_file(path)


def run_sbd_solve(fcidump_path: Path, adet_path: Path, out_dir: Path, tag: str,
                  numa_node: str = "0", ranks: int = 4, threads: int = 3,
                  tol: float = 1e-7, block: int = 20, max_iter: int = 60,
                  save_vec: bool = True) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = f"{SBD_ROOT / 'env/bin'}:{env.get('PATH', '')}"
    env["OMP_NUM_THREADS"] = str(threads)

    save_prefix = out_dir / f"sbd_vec_{tag}"
    # Choose grid factors adet_comm_size * bdet_comm_size == ranks
    if ranks == 4:
        ac, bc = 2, 2
    elif ranks == 2:
        ac, bc = 2, 1
    else:
        ac, bc = 1, 1

    cmd = [
        "/usr/bin/time", "-v",
        "nice", "-n", "10",
        "numactl", f"--cpunodebind={numa_node}", f"--membind={numa_node}",
        "mpirun", "--bind-to", "none", "-np", str(ranks),
        "-x", f"OMP_NUM_THREADS={threads}",
        str(SBD_BIN),
        "--fcidump", str(fcidump_path),
        "--adetfile", str(adet_path),
        "--method", "0",
        "--block", str(block),
        "--iteration", str(max_iter),
        "--tolerance", str(tol),
        "--adet_comm_size", str(ac),
        "--bdet_comm_size", str(bc),
        "--task_comm_size", "1",
        "--shuffle", "0",
        "--carryover_type", "0",
        "--rdm", "0",
    ]
    if save_vec:
        cmd += ["--savename", str(save_prefix)]

    log_path = out_dir / f"sbd_{tag}.log"
    time_path = out_dir / f"sbd_{tag}.time"
    t0 = time.time()
    with log_path.open("w", encoding="utf-8") as fout, time_path.open("w", encoding="utf-8") as ferr:
        proc = subprocess.run(cmd, stdout=fout, stderr=ferr, env=env, check=False)
    wall_s = time.time() - t0

    log_txt = log_path.read_text(encoding="utf-8", errors="replace")
    time_txt = time_path.read_text(encoding="utf-8", errors="replace")

    energies = re.findall(r"Energy\s*=\s*([-+]?\d+\.\d+(?:[eE][-+]?\d+)?)", log_txt)
    resids = re.findall(r"\(tol=([-+]?\d+\.\d+(?:[eE][-+]?\d+)?)\)", log_txt)
    if not resids:
        resids = re.findall(r"Residual\s*=\s*([-+]?\d+\.\d+(?:[eE][-+]?\d+)?)", log_txt)
    rss_m = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", time_txt)
    peak_rss_gib = int(rss_m.group(1)) / (1024.0 ** 2) if rss_m else None

    return dict(
        tag=tag,
        exit_code=proc.returncode,
        energy_eh=float(energies[-1]) if energies else None,
        residual_eh=float(resids[-1]) if resids else None,
        peak_rss_gib=round(peak_rss_gib, 3) if peak_rss_gib is not None else None,
        wall_s=round(wall_s, 2),
        ranks=ranks,
        threads_per_rank=threads,
        numa_node=numa_node,
        adet_file=str(adet_path),
        savename=str(save_prefix) if save_vec else None,
        log_file=str(log_path),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True, type=Path, help="Rotated spatial FCIDUMP (e.g. COO or P2b)")
    ap.add_argument("--seed-state", required=True, type=Path, help="FastUHF .npz state (A, B, civ, energy) at K=1024 or 2048")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--sizes", default="3200,5000", help="Comma-separated K values (d = K^2)")
    ap.add_argument("--numa", default="0")
    ap.add_argument("--ranks", type=int, default=4)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--tol", type=float, default=1e-7)
    args = ap.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    d = fcidump.read(str(args.fcidump), verbose=0)
    h1 = np.asarray(d["H1"], dtype=np.float64)
    g2 = ao2mo.restore(1, d["H2"], NORB)
    ecore = float(d["ECORE"])

    z = np.load(args.seed_state)
    A0 = np.asarray(z["A"], dtype=np.int64)
    B0 = np.asarray(z["B"], dtype=np.int64)
    civ0 = np.asarray(z["civ"], dtype=np.float64)
    e0 = float(z["energy"][0])

    # Build PT2 ranked candidate pool from top-16 strings of the seed state
    H = UHFHam(h1, h1, g2, g2, g2, NORB, (NA, NB), ecore)
    S = FastUHF(H)
    S.build(A0, B0)
    wa = (civ0 ** 2).sum(1) + (civ0 ** 2).sum(0)
    cand = np.unique(np.concatenate([singles_doubles(int(x), NORB) for x in A0[np.argsort(-wa)[:16]]]))
    sizes = sorted(int(x) for x in args.sizes.split(","))
    max_add = max(0, max(sizes) - len(A0))
    print(f"Scoring {len(cand)} PT2 candidates from K={len(A0)} seed to grow up to K={max(sizes)}...", flush=True)
    pa_ranked, _ = fast_pt2_select(S, civ0, e0, "a", cand, max_add, nother=32)

    results = []
    for K in sizes:
        need = max(0, K - len(A0))
        Ak = np.unique(np.concatenate([A0, pa_ranked[:need]]))
        adet_path = args.outdir / f"adets_K{len(Ak)}.txt"
        sha_ad = write_adets(adet_path, Ak)
        print(f"=== Running SBD K={len(Ak)} (d={len(Ak)**2:,}) ===", flush=True)
        res = run_sbd_solve(
            args.fcidump, adet_path, args.outdir, tag=f"K{len(Ak)}",
            numa_node=args.numa, ranks=args.ranks, threads=args.threads, tol=args.tol,
        )
        res["K"] = int(len(Ak))
        res["d"] = int(len(Ak) ** 2)
        res["adet_sha256"] = sha_ad
        results.append(res)
        print(json.dumps(res), flush=True)

    summary = dict(
        fcidump=str(args.fcidump),
        fcidump_sha256=sha256_file(args.fcidump),
        seed_state=str(args.seed_state),
        seed_K=int(len(A0)),
        seed_energy_eh=e0,
        runs=results,
    )
    (args.outdir / "sbd_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
