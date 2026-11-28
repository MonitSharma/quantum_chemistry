"""Independent fresh-process verifier for 4Fe-4S Milestone 3a QRE-SCI (6 K=512 states, d=262,144)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import sha256_file  # noqa: E402

EXPECTED_LF_SHA = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
NORB, NA, NB = 36, 27, 27


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("/home/hclau/quantum_chemistry_main"))
    ap.add_argument("--sci-dir", type=Path, default=Path("/home/hclau/swarm_runs/fe4s4/m3_qre_sci_p2b"))
    ap.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--basis-npz", type=Path, default=Path("/home/hclau/quantum_chemistry_main/results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz"))
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    for p in (str(args.repo_root), str(args.repo_root / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"), str(AUDIT_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)

    from pyscf import ao2mo
    from pyscf.tools import fcidump
    from fast_uhf import FastUHF
    from uhf_sci import UHFHam
    from uhf_small import SmallUHF

    t0 = time.time()
    fc_sha = sha256_file(args.fcidump)
    basis_sha = sha256_file(args.basis_npz)
    d = fcidump.read(str(args.fcidump), verbose=0)
    h1_raw = np.asarray(d["H1"], dtype=np.float64)
    g2_raw = ao2mo.restore(1, np.asarray(d["H2"], dtype=np.float64), NORB)
    ecore = float(d["ECORE"])

    u = np.asarray(np.load(args.basis_npz)["u"], dtype=np.float64)
    eye = np.eye(NORB, dtype=np.float64)
    orth = float(np.abs(u.T @ u - eye).max())
    h1r = u.T @ h1_raw @ u
    g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2_raw, u, u, u, u, optimize=True)
    ham = UHFHam(h1r, h1r, g2r, g2r, g2r, NORB, (NA, NB), ecore)

    max_mask = (1 << NORB) - 1
    state_files = sorted(args.sci_dir.glob("qre_sci_*_K512.npz"))
    replays = []
    small_xcheck = None
    all_pass = (fc_sha == EXPECTED_LF_SHA) and (orth < 1e-12) and (len(state_files) == 6)

    for sp in state_files:
        z = np.load(sp)
        A = np.asarray(z["A"], dtype=np.int64)
        B = np.asarray(z["B"], dtype=np.int64)
        civ = np.asarray(z["civ"], dtype=np.float64)
        src_e = float(z["energy"][0])
        src_s2 = float(z["s2"][0])

        bad_a = sum(1 for x in A.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != NA)
        bad_b = sum(1 for x in B.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != NB)
        dup_a = len(A) - len(set(A.tolist()))
        dup_b = len(B) - len(set(B.tolist()))
        sector_ok = (bad_a == 0) and (bad_b == 0) and (dup_a == 0) and (dup_b == 0) and (civ.shape == (len(A), len(B)))

        F = FastUHF(ham)
        F.build(A, B)
        er, rr, nrm = F.energy_and_residual(civ)
        s2r = F.compute_s2(civ, eye, eye)
        de = float(er - src_e)
        ds2 = float(s2r - src_s2)

        # Independent SmallUHF matvec cross-check on headline frag4_chi64_noisy_K512
        if sp.name == "qre_sci_frag4_chi64_noisy_K512.npz":
            su = SmallUHF(ham, max_dense=0)
            su.build(A, B)
            v = civ.ravel() / np.linalg.norm(civ)
            hv = su.matvec(v)
            e_sm = float(np.dot(v, hv) + ecore)
            r_sm = float(np.linalg.norm(hv - np.dot(v, hv) * v))
            small_xcheck = {
                "state_file": sp.name,
                "small_uhf_energy_eh": e_sm,
                "delta_vs_fast_uhf_eh": float(e_sm - er),
                "small_uhf_resid_eh": r_sm,
                "passed": abs(e_sm - er) < 1e-10 and r_sm < 1e-7,
            }
            if not small_xcheck["passed"]:
                all_pass = False

        ok = sector_ok and abs(nrm - 1.0) < 1e-8 and abs(de) < 1e-8 and rr < 1e-7 and abs(ds2) < 1e-8
        if not ok:
            all_pass = False
        rec = {
            "state_file": sp.name,
            "state_sha256": sha256_file(sp),
            "K": int(len(A)),
            "d": int(len(A) * len(B)),
            "sector_ok": sector_ok,
            "recorded_energy_eh": src_e,
            "replay_energy_eh": er,
            "delta_eh": de,
            "norm": nrm,
            "replay_resid_eh": rr,
            "recorded_s2": src_s2,
            "replay_s2": s2r,
            "delta_s2": ds2,
            "status": "PASS" if ok else "FAIL",
        }
        replays.append(rec)
        print(f"[{sp.name}] {rec['status']} d={rec['d']} E={er:.10f} dE={de:.2e} res={rr:.2e} S2={s2r:.4f}", flush=True)

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe4s4_m3a_sci.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "fcidump_sha256": fc_sha,
        "fcidump_sha256_match": fc_sha == EXPECTED_LF_SHA,
        "basis_sha256": basis_sha,
        "orth_maxdev": orth,
        "n_states_checked": len(replays),
        "small_uhf_crosscheck": small_xcheck,
        "all_passed": all_pass,
        "wall_s": round(time.time() - t0, 2),
        "replays": replays,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
