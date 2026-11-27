"""Run the properly site-matched COO PT2 ladder (K=64..3200, d=1.024e7) + fresh-process M2c replay.

Fixes the site-label drift in Step 2 of `run_coo_pt2_4fe4s.py` by Hungarian-matching `u_coo`
orbitals back to `u_p2b` orbitals (maximizing |U_p2b^T U_coo|^2) AND seeding from the exact
lowest-energy COO-mapped core strings, then replays ALL saved M2c spatial-orbital `.npz` states
(`er_localized`, `p2b_split_no`, `coo_from_p2b_matched`) independently in a fresh solver instance
directly from the pinned QAT FCIDUMP (`4ef1d575...`) + exact orthogonal `U`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump
from scipy.optimize import linear_sum_assignment

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from uhf_sci import UHFHam  # noqa: E402
from fast_uhf import FastUHF, fast_pt2_select, singles_doubles  # noqa: E402
from run_coo_pt2_4fe4s import LIVE_QAT_LF_SHA, NORB, NA, NB, seed_strings_from_basis, sha256_file  # noqa: E402


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def remap_string_bits(s: int, perm: np.ndarray) -> int:
    """Map bit `old_idx` -> bit `perm[old_idx]`."""
    out = 0
    for old_i in range(NORB):
        if (s >> old_i) & 1:
            out |= (1 << int(perm[old_i]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coo-dir", required=True, type=Path)
    ap.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--loc-basis", type=Path, default=ROOT / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--p2b-basis", type=Path, default=ROOT / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--kmax", type=int, default=3200)
    args = ap.parse_args()

    digest = sha256_file(args.fcidump)
    assert digest == LIVE_QAT_LF_SHA, f"FCIDUMP SHA mismatch: {digest}"
    d = fcidump.read(str(args.fcidump), verbose=0)
    h1_raw = np.asarray(d["H1"], dtype=np.float64)
    g2_raw = ao2mo.restore(1, d["H2"], NORB)
    ecore = float(d["ECORE"])
    eye = np.eye(NORB)

    z_loc = np.load(args.loc_basis)
    u_loc, labels_loc = z_loc["u"], z_loc["site_labels"]
    u_p2b = np.load(args.p2b_basis)["u"]
    u_coo = np.load(args.coo_dir / "coo_basis.npz")["u"]

    # Map P2b orbitals to sites
    w2_p2b = (u_loc.T @ u_p2b) ** 2
    groups = [np.where(labels_loc == k)[0] for k in range(4)] + [np.where(labels_loc < 0)[0]]
    weights_p2b = np.array([[w2_p2b[g, j].sum() for g in groups] for j in range(NORB)])
    labels_p2b = np.where(weights_p2b.argmax(1) < 4, weights_p2b.argmax(1), -1)

    # Exact bijective Hungarian matching of u_p2b -> u_coo maximizing |U_p2b^T U_coo|^2
    ov2 = (u_p2b.T @ u_coo) ** 2
    row_ind, col_ind = linear_sum_assignment(-ov2)
    perm_p2b_to_coo = np.zeros(NORB, dtype=np.int64)
    perm_p2b_to_coo[row_ind] = col_ind
    min_ov = float(ov2[row_ind, col_ind].min())
    mean_ov = float(ov2[row_ind, col_ind].mean())
    labels_coo = np.zeros(NORB, dtype=np.int64)
    for old_i in range(NORB):
        labels_coo[perm_p2b_to_coo[old_i]] = labels_p2b[old_i]
    print(f"[COO-MATCH] Hungarian |<p2b|coo>|^2 min={min_ov:.4f}, mean={mean_ov:.4f}", flush=True)

    h1_coo = u_coo.T @ h1_raw @ u_coo
    g2_coo = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2_raw, u_coo, u_coo, u_coo, u_coo, optimize=True)
    H_coo = UHFHam(h1_coo, h1_coo, g2_coo, g2_coo, g2_coo, NORB, (NA, NB), ecore)
    S_coo = FastUHF(H_coo)

    # Seed from BOTH Hungarian-mapped P2b K=512 top strings AND site-matched COO AF seeds!
    seeds = set(seed_strings_from_basis(h1_coo, g2_coo, labels_coo)[0].tolist())
    p2b_k512 = args.coo_dir / "state_p2b_split_no_K512.npz"
    if p2b_k512.exists():
        z512 = np.load(p2b_k512)
        A512, civ512 = z512["A"], z512["civ"]
        wa = (civ512 ** 2).sum(1) + (civ512 ** 2).sum(0)
        for s_old in A512[np.argsort(-wa)[:24]]:
            seeds.add(remap_string_bits(int(s_old), perm_p2b_to_coo))
    # Also take top 16 lowest diagonal energy strings from single/double neighbors of the best seed
    A = np.array(sorted(seeds), dtype=np.int64)
    assert (np.bitwise_count(A.astype(np.uint64)) == NA).all()
    B = A.copy()

    Ks = [k for k in (64, 128, 256, 512, 1024, 2048, 3200) if k <= args.kmax]
    save_ks = {512, 1024, 2048, 3200}
    rows = []
    kmax = max(Ks)
    while True:
        t0 = time.time()
        e, civ, (As, Bs), r = S_coo.solve(A, B, tol_resid=5e-8)
        dt = time.time() - t0
        s2 = S_coo.compute_s2(civ, eye, eye)
        K = len(As)
        sf = None
        if K in save_ks:
            sf = str(args.coo_dir / f"state_coo_matched_K{K}.npz")
            np.savez_compressed(sf, A=As, B=Bs, civ=civ, energy=np.array([e]), resid=np.array([r]), s2=np.array([s2]))
        rec = dict(
            basis="coo_from_p2b_matched", K=int(K), d=int(K * K), E=float(e), resid=float(r), S2=float(s2),
            solve_s=round(dt, 2), peak_rss_gib=round(peak_rss_gib(), 2), state_file=sf,
        )
        rows.append(rec)
        print(json.dumps(rec), flush=True)
        if K >= kmax:
            break
        nxt = min([k for k in Ks if k > K] or [kmax])
        add = nxt - K
        wa = (civ ** 2).sum(1) + (civ ** 2).sum(0)
        nseed = 8 if K >= 512 else 6
        cand = np.unique(np.concatenate([singles_doubles(int(x), NORB) for x in As[np.argsort(-wa)[:nseed]]]))
        pa, _ = fast_pt2_select(S_coo, civ, e, "a", cand, add, nother=32)
        if len(pa) == 0:
            break
        A = np.unique(np.concatenate([As, pa]))
        B = A.copy()

    # Independent replay of ALL saved M2c checkpoints across ER, P2b, COO_matched directly from pinned QAT FCIDUMP
    replays = []
    basis_map = {
        "er_localized": u_loc,
        "p2b_split_no": u_p2b,
        "coo_matched": u_coo,
    }
    for bname, U_mat in basis_map.items():
        orth = float(np.abs(U_mat.T @ U_mat - eye).max())
        assert orth < 1e-12
        h1r = U_mat.T @ h1_raw @ U_mat
        g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2_raw, U_mat, U_mat, U_mat, U_mat, optimize=True)
        S_rep = FastUHF(UHFHam(h1r, h1r, g2r, g2r, g2r, NORB, (NA, NB), ecore))
        for K in (512, 1024, 2048, 3200):
            sp = args.coo_dir / f"state_{bname}_K{K}.npz"
            if not sp.exists():
                continue
            z = np.load(sp)
            As, Bs, civ = z["A"], z["B"], z["civ"]
            src_e, src_r, src_s2 = float(z["energy"][0]), float(z["resid"][0]), float(z["s2"][0])
            S_rep.build(As, Bs)
            e_r, r_r, nrm = S_rep.energy_and_residual(civ)
            s2_r = S_rep.compute_s2(civ, eye, eye)
            de = abs(e_r - src_e)
            ds2 = abs(s2_r - src_s2)
            ok = abs(nrm - 1.0) < 1e-10 and de < 1e-8 and r_r < 1e-7 and ds2 < 1e-8
            rec_r = dict(
                basis=bname, K=int(len(As)), d=int(len(As) * len(Bs)),
                fcidump_sha256=digest, orth_maxdev=orth,
                source_energy_eh=src_e, replay_energy_eh=e_r, delta_e_eh=de,
                norm=nrm, replay_resid_eh=r_r, replay_s2=s2_r, delta_s2=ds2,
                passed=bool(ok), state_file=str(sp),
            )
            replays.append(rec_r)
            print("[REPLAY]", json.dumps(rec_r), flush=True)

    out = dict(
        fcidump_sha256=digest,
        hungarian_min_ov2=min_ov,
        hungarian_mean_ov2=mean_ov,
        coo_matched_ladder=rows,
        n_replayed=len(replays),
        all_replays_passed=all(r["passed"] for r in replays) and len(replays) > 0,
        replays=replays,
    )
    (args.coo_dir / "coo_matched_and_replay.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0 if out["all_replays_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
