"""Independent fresh-process verifier for 4Fe-4S Milestone 2c (COO + 12 retained PT2 states through K=3200, d=10.24M)."""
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

from audit_hamiltonian import audit_hamiltonian, sha256_file  # noqa: E402

NORB, NA, NB = 36, 27, 27
EXPECTED_STATES = [
    ("er_localized", "state_er_localized_K512.npz"),
    ("er_localized", "state_er_localized_K1024.npz"),
    ("er_localized", "state_er_localized_K2048.npz"),
    ("er_localized", "state_er_localized_K3200.npz"),
    ("p2b_split_no", "state_p2b_split_no_K512.npz"),
    ("p2b_split_no", "state_p2b_split_no_K1024.npz"),
    ("p2b_split_no", "state_p2b_split_no_K2048.npz"),
    ("p2b_split_no", "state_p2b_split_no_K3200.npz"),
    ("coo_matched", "state_coo_matched_K512.npz"),
    ("coo_matched", "state_coo_matched_K1024.npz"),
    ("coo_matched", "state_coo_matched_K2048.npz"),
    ("coo_matched", "state_coo_matched_K3200.npz"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--fe4s4-scripts", type=Path, required=True)
    ap.add_argument("--coo-dir", type=Path, required=True)
    ap.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--loc-basis", type=Path, required=True)
    ap.add_argument("--p2b-basis", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    os.environ["QCHEM_REPO_ROOT"] = str(args.repo_root)
    for p in (str(args.repo_root), str(args.repo_root / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"), str(args.fe4s4_scripts)):
        if p not in sys.path:
            sys.path.insert(0, p)

    from pyscf import ao2mo
    from pyscf.tools import fcidump
    from fast_uhf import FastUHF
    from uhf_sci import UHFHam
    from uhf_small import SmallUHF

    t0 = time.time()
    canonical = args.repo_root / "results/project_state/CANONICAL_STATUS.json"
    coo_basis_path = args.coo_dir / "coo_basis.npz"
    coo_fci_path = args.coo_dir / "fcidump_4fe4s_coo.txt"

    # 1. Gate 1: Pinned QAT 4Fe-4S FCIDUMP + exact orthogonal U tensor equivalence for coo_basis.npz -> fcidump_4fe4s_coo.txt
    ham_coo_audit = audit_hamiltonian(
        args.fcidump,
        system="4fe4s",
        canonical_path=canonical,
        u_path=coo_basis_path,
        u_key="u",
        rotated_fcidump_path=coo_fci_path if coo_fci_path.is_file() else None,
    )
    print(
        f"[Gate 1 COO FCIDUMP] status={ham_coo_audit['status']} "
        f"orth={ham_coo_audit['orbital_transform_u']['max_abs_utu_minus_i']:.2e} "
        f"rot={ham_coo_audit.get('rotated_fcidump_check', {}).get('max_abs_delta_h1_eh')}/"
        f"{ham_coo_audit.get('rotated_fcidump_check', {}).get('max_abs_delta_eri_eh')}",
        flush=True,
    )

    # Load raw QAT integrals once
    d = fcidump.read(str(args.fcidump), verbose=0)
    h1_raw = np.asarray(d["H1"], dtype=np.float64)
    g2_raw = ao2mo.restore(1, d["H2"], NORB)
    ecore = float(d["ECORE"])
    eye = np.eye(NORB, dtype=np.float64)

    basis_files = {
        "er_localized": args.loc_basis,
        "p2b_split_no": args.p2b_basis,
        "coo_matched": coo_basis_path,
    }
    basis_info = {}
    hams = {}
    for bname, bpath in basis_files.items():
        U = np.asarray(np.load(bpath)["u"], dtype=np.float64)
        orth = float(np.abs(U.T @ U - eye).max())
        h1_b = U.T @ h1_raw @ U
        g2_b = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2_raw, U, U, U, U, optimize=True)
        hams[bname] = UHFHam(h1_b, h1_b, g2_b, g2_b, g2_b, NORB, (NA, NB), ecore)
        basis_info[bname] = {
            "path": str(bpath),
            "sha256": sha256_file(bpath),
            "orth_maxdev": orth,
            "orth_pass": orth < 1e-12,
        }

    # 2. Independent SmallUHF matvec cross-check on state_coo_matched_K512.npz
    z512 = np.load(args.coo_dir / "state_coo_matched_K512.npz")
    A5, B5, C5 = np.asarray(z512["A"], np.int64), np.asarray(z512["B"], np.int64), np.asarray(z512["civ"], np.float64)
    su = SmallUHF(hams["coo_matched"], max_dense=0)
    su.build(A5, B5)
    v5 = C5.ravel() / np.linalg.norm(C5)
    hv5 = su.matvec(v5)
    e5_small = float(np.dot(v5, hv5) + ecore)
    r5_small = float(np.linalg.norm(hv5 - np.dot(v5, hv5) * v5))
    small_xcheck = {
        "state_file": "state_coo_matched_K512.npz",
        "small_uhf_energy_eh": e5_small,
        "recorded_energy_eh": float(z512["energy"][0]),
        "delta_eh": float(e5_small - float(z512["energy"][0])),
        "residual_eh": r5_small,
        "passed": abs(e5_small - float(z512["energy"][0])) < 1e-8 and r5_small < 1e-7,
    }
    print(f"[SmallUHF crosscheck coo_matched K512] dE={small_xcheck['delta_eh']:.2e} res={r5_small:.2e} pass={small_xcheck['passed']}", flush=True)

    # 3. Independently replay all 12 persisted state checkpoints
    max_mask = (1 << NORB) - 1
    replays = []
    all_pass = (ham_coo_audit["status"] == "PASS") and small_xcheck["passed"] and all(b["orth_pass"] for b in basis_info.values())
    for bname, fname in EXPECTED_STATES:
        sp = args.coo_dir / fname
        z = np.load(sp)
        A = np.asarray(z["A"], dtype=np.int64)
        B = np.asarray(z["B"], dtype=np.int64)
        civ = np.asarray(z["civ"], dtype=np.float64)
        src_e = float(z["energy"][0])
        src_r = float(z["resid"][0])
        src_s2 = float(z["s2"][0])

        bad_a = sum(1 for x in A.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != NA)
        bad_b = sum(1 for x in B.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != NB)
        dup_a = len(A) - len(set(A.tolist()))
        dup_b = len(B) - len(set(B.tolist()))
        sector_ok = (bad_a == 0) and (bad_b == 0) and (dup_a == 0) and (dup_b == 0) and (civ.shape == (len(A), len(B)))

        F = FastUHF(hams[bname])
        F.build(A, B)
        e_rep, r_rep, norm = F.energy_and_residual(civ)
        s2_rep = F.compute_s2(civ, eye, eye)
        de = float(e_rep - src_e)
        ds2 = float(s2_rep - src_s2)
        ok = (
            sector_ok
            and abs(norm - 1.0) < 1e-8
            and abs(de) < 1e-8
            and r_rep < 1e-7
            and abs(ds2) < 1e-8
        )
        if not ok:
            all_pass = False
        rec = {
            "basis": bname,
            "state_file": fname,
            "state_sha256": sha256_file(sp),
            "K": int(len(A)),
            "d": int(len(A) * len(B)),
            "sector_ok": sector_ok,
            "recorded_energy_eh": src_e,
            "replay_energy_eh": e_rep,
            "delta_eh": de,
            "norm": norm,
            "recorded_resid_eh": src_r,
            "replay_resid_eh": r_rep,
            "recorded_s2": src_s2,
            "replay_s2": s2_rep,
            "delta_s2": ds2,
            "status": "PASS" if ok else "FAIL",
        }
        replays.append(rec)
        print(f"[{fname}] {rec['status']} d={rec['d']} E={e_rep:.10f} dE={de:.2e} res={r_rep:.2e} S2={s2_rep:.4f}", flush=True)

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe4s4_m2c_coo.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "all_passed": all_pass and len(replays) == 12,
        "n_states_checked": len(replays),
        "wall_s": round(time.time() - t0, 2),
        "gate_1_coo_fcidump": {
            "status": ham_coo_audit["status"],
            "orth_err": ham_coo_audit["orbital_transform_u"]["max_abs_utu_minus_i"],
            "rotated_check": ham_coo_audit.get("rotated_fcidump_check"),
            "defects": ham_coo_audit["defects"],
        },
        "bases": basis_info,
        "small_uhf_crosscheck": small_xcheck,
        "replays": replays,
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0 if out["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
