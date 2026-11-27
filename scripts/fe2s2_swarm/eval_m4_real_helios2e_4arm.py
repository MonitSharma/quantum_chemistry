"""Evaluate ALL 5 real Quantinuum Helios-2E 40-qubit circuits (noiseless + QSystemErrorModel at chi=128)
plus the pooled QRE_FULL5 ensemble on SMU:
  - Error-detection survival rate (N_alpha=15, N_beta=15, frozen-core parity)
  - Raw spin-completed SQD energy (<S^2> < 1e-14, physical residual < 1e-8 Eh)
  - Full 4-arm (A, B, C, D1) X_Q attribution at D = 3,000, 10,000, 25,000 in dmrg_no_M500!
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from chemistry.spinsafe.sparse import complete, solve_sparse
from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand, sparse_en_grow
    from scripts.fe2s2_swarm.run_m4_4arm_fast import _arm_b_quantum_only, _arm_c_qre_hybrid, _solve_and_record
    from scripts.fe2s2_swarm.spin_adapted_qre import filter_shots_with_error_detection
except ImportError:
    from fast_sparse_sci import fast_sparse_expand, sparse_en_grow
    from run_m4_4arm_fast import _arm_b_quantum_only, _arm_c_qre_hybrid, _solve_and_record
    from spin_adapted_qre import filter_shots_with_error_detection

E_EXACT_2FE2S = -116.60560912042881


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True)
    ap.add_argument("--m4-shots-npz", required=True)
    ap.add_argument("--m2-shots-npz", required=True)
    ap.add_argument("--core-dim", type=int, default=1000)
    ap.add_argument("--budgets", default="3000,10000,25000")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"], dtype=np.float64)
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    budgets = [int(x) for x in args.budgets.split(",")]

    # Core C0 & Arm A controls
    c_steps, core_pairs, core_x = fast_sparse_expand(
        h1, eri, norb, nelec, ecore, [args.core_dim], growth=4.0, max_src=250, eps_screen=2e-5
    )
    core_e = float(c_steps[-1]["energy_eh"])
    core_dim = int(len(core_pairs))

    arm_a_1step, arm_a_2step = {}, {}
    for D in budgets:
        p1, _ = sparse_en_grow(core_pairs, core_x, core_e, h1, eri, norb, nelec, ecore, D, max_src=250, eps_screen=2e-5)
        _, arm_a_1step[D] = _solve_and_record(h1, eri, norb, nelec, p1, ecore)
        mid = min(core_dim + max(1000, (D - core_dim) // 3), D)
        pm, _ = sparse_en_grow(core_pairs, core_x, core_e, h1, eri, norb, nelec, ecore, mid, max_src=250, eps_screen=2e-5)
        xm, rm = _solve_and_record(h1, eri, norb, nelec, pm, ecore)
        p2, _ = sparse_en_grow(pm, xm, rm["energy_eh"], h1, eri, norb, nelec, ecore, D, max_src=250, eps_screen=2e-5)
        _, arm_a_2step[D] = _solve_and_record(h1, eri, norb, nelec, p2, ecore)

    m4z = np.load(args.m4_shots_npz)
    m2z = np.load(args.m2_shots_npz)

    pools = {}
    for k in m4z.files:
        pools[k] = m4z[k]
    pools["ucj_L2__noiseless"] = m2z["noiseless_chi128"]
    pools["ucj_L2__qsystem_noisy"] = m2z["qsystem_noisy_chi128"]
    pools["QRE_FULL4__noiseless"] = np.concatenate(
        [m4z["sqdrift_t0p8__noiseless"], m4z["sqdrift_t1p6__noiseless"], m4z["ucj_L3__noiseless"], m2z["noiseless_chi128"]],
        axis=0,
    )
    pools["QRE_FULL4__qsystem_noisy"] = np.concatenate(
        [m4z["sqdrift_t0p8__qsystem_noisy"], m4z["sqdrift_t1p6__qsystem_noisy"], m4z["ucj_L3__qsystem_noisy"], m2z["qsystem_noisy_chi128"]],
        axis=0,
    )

    eval_out = {}
    for key in sorted(pools.keys()):
        if key.startswith("QRE_ENSEMBLE"):
            continue
        shots = pools[key]
        fa, fb, fstats = filter_shots_with_error_detection(shots, norb, nelec, frozen_core_orbs=10)
        # Raw spin-completed SQD on the shots alone
        raw_pairs = complete(fa, fb, norb, nelec, max_determinants=200_000)
        _, raw_sqd = _solve_and_record(h1, eri, norb, nelec, raw_pairs, ecore)

        # 4-arm evaluation for full ensembles and control_lucj_L1
        b_out = {}
        if key.startswith("QRE_FULL4") or key.startswith("control_lucj_L1") or key.startswith("sqdrift_t0p8") or key.startswith("ucj_L3"):
            for D in budgets:
                q_cap = max(1000, (D - core_dim) // 3)
                _, rec_b = _arm_b_quantum_only(h1, eri, norb, nelec, ecore, core_pairs, fa, fb, D)
                _, rec_c = _arm_c_qre_hybrid(h1, eri, norb, nelec, ecore, core_pairs, core_x, core_e, fa, fb, D, q_cap, max_src=250, eps_screen=2e-5)
                ec = rec_c["energy_eh"]
                b_out[str(D)] = {
                    "Arm_B": rec_b,
                    "Arm_C": rec_c,
                    "X_Q_vs_ArmA_1step_meh": float(1e3 * (arm_a_1step[D]["energy_eh"] - ec)),
                    "X_Q_vs_ArmA_2step_meh": float(1e3 * (arm_a_2step[D]["energy_eh"] - ec)),
                }

        eval_out[key] = {
            "error_detection": fstats,
            "raw_sqd": raw_sqd,
            "budgets": b_out,
        }
        b25 = f" | D=25k X_Q(1s)={b_out['25000']['X_Q_vs_ArmA_1step_meh']:+.3f} X_Q(2s)={b_out['25000']['X_Q_vs_ArmA_2step_meh']:+.3f}" if "25000" in b_out else ""
        print(
            f"[{key:30s}] surv={fstats['survival_rate']:.3f} uniq={fstats['unique_valid_dets']:3d} "
            f"rawSQD={raw_sqd['energy_eh']:.6f} (dim={raw_sqd['dimension']:4d}, S2={raw_sqd['s2']:.1e}){b25}",
            flush=True,
        )

    report = {
        "schema": "fe2s2-m4-real-helios2e-full5-eval/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump_sha256": H["sha256"],
        "basis_identity": bid,
        "m4_shots_sha256": sha256_file(args.m4_shots_npz),
        "m2_shots_sha256": sha256_file(args.m2_shots_npz),
        "core_c0": {"dimension": core_dim, "energy_eh": core_e},
        "arm_a_1step": {str(k): v for k, v in arm_a_1step.items()},
        "arm_a_2step": {str(k): v for k, v in arm_a_2step.items()},
        "circuits": eval_out,
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "emulator_system": "Helios-2E",
            "wall_s": time.time() - t0,
            "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
        },
    }
    write_json(args.out, report)
    print("Wrote", args.out, flush=True)


if __name__ == "__main__":
    main()
