"""Evaluate exact spin-completed SQD energy on SMU for every chi point in Milestone 2's
Helios-2E calibration shot archive, comparing directly to exact ffsim 5-seed SQD.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from chemistry.spinsafe.sparse import complete, solve_sparse
from chemistry.spinsafe.workflow import write_json
from chemistry.teacher.hamiltonian import load_fcidump, rotate
try:
    from scripts.fe2s2_swarm.spin_adapted_qre import filter_shots_with_error_detection
except ImportError:
    from spin_adapted_qre import filter_shots_with_error_detection


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True)
    ap.add_argument("--shots-npz", required=True)
    ap.add_argument("--frozen-core-orbs", type=int, default=10)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"], dtype=np.float64)
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    h1, eri = rotate(H, U)
    ecore = float(H["ecore"])

    z = np.load(args.shots_npz)
    results = {}
    for key in z.files:
        t0 = time.time()
        shots = z[key]
        fa, fb, fstats = filter_shots_with_error_detection(
            shots, norb, nelec, frozen_core_orbs=args.frozen_core_orbs
        )
        # Also evaluate sector-only (no frozen-core filter) for noisy comparison
        sa_sec, sb_sec, sec_stats = filter_shots_with_error_detection(
            shots, norb, nelec, frozen_core_orbs=0
        )
        entry = {"error_detected": fstats, "sector_only": sec_stats}
        for label, a_arr, b_arr in [("error_detected", fa, fb), ("sector_only", sa_sec, sb_sec)]:
            if len(a_arr) == 0:
                entry[f"sqd_{label}"] = {"status": "no_valid_shots"}
                continue
            pairs = complete(a_arr, b_arr, norb, nelec, max_determinants=200_000)
            _, _, sol = solve_sparse(h1, eri, norb, nelec, pairs, ecore, tol=1e-8, maxsub=30, keep=8)
            entry[f"sqd_{label}"] = {
                "dimension": int(sol["dimension"]),
                "energy_eh": float(sol["energy_eh"]),
                "s2": float(sol["s2"]),
                "physical_residual_eh": float(sol["physical_residual_eh"]),
                "gate_passed": bool(sol["gate"]["passed"]),
            }
        entry["wall_s"] = time.time() - t0
        results[key] = entry
        print(
            f"[{key:24s}] surv={fstats['survival_rate']:.3f} "
            f"dim={entry['sqd_error_detected'].get('dimension')} "
            f"E={entry['sqd_error_detected'].get('energy_eh')}",
            flush=True,
        )

    write_json(args.out, results)


if __name__ == "__main__":
    main()
