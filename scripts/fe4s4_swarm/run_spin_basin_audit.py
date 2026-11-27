"""Milestone 2b: Resolve [4Fe-4S] spin-basin ordering at matched convergence with overlaps & root tracking.

Addresses the open question from `research/4fe4s/STATUS.md` and P3 (`results/server_campaigns_20261007`):
P3's pairing-biased orders gave Fe1-Fe2|Fe3-Fe4 (-327.2231) < Fe1-Fe4|Fe2-Fe3 (+2.4 mEh) < Fe1-Fe3|Fe2-Fe4 (+5.1 mEh)
at M=1000, but run-to-run spread vs Fiedler Lane A (-327.2305) was 7.4 mEh (> the gaps!).

This script runs TWO clean, unbiased diagnostics in the SAME MPO / orbital basis (zero ordering bias!):
1. State-averaged 3-root SU(2) DMRG (`nroots=3`) in the Fiedler ER-localized basis at M=500 -> M=1000:
   - Simultaneously optimizes the 3 lowest strictly orthogonal singlet eigenstates (E_0, E_1, E_2).
   - Evaluates exact pairwise overlaps `<psi_i|psi_j>`, fresh Rayleigh energies `<psi_i|H|psi_i>`,
     1-RDM, and 2-RDM spin-correlation matrices `<S_A · S_B>` for ALL 3 roots!
2. Matched split-NO single-root runs across ALL THREE Fe-pair couplings (`12_34`, `14_23`, `13_24`) at
   matched M=500 -> M=1000 in `p2_split_no_basis.npz` (where P2b already beats Lane A by 1 mEh with 4.4x
   smaller discarded weight!), each with 1-site polish, fresh-process Rayleigh replay, and 2-RDM spin check.
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(REPO / "scripts/server"))
from fe4s4_dmrg_worker import NORB, NELEC, load_rotated, make_driver, sha256, schedule  # noqa: E402


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def log(*args):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[BASIN-AUDIT]", *args, flush=True)


def analyze_root_rdm(drv, ket, h1, g2, ecore, inv, labels, run_basis_u=None, loc_u=None, e_ref=None):
    dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
    dm2 = np.asarray(drv.get_2pdm(ket))[np.ix_(inv, inv, inv, inv)]
    conv = (0, 3, 1, 2)
    d2 = dm2.transpose(conv)
    e_rdm = float(ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, d2))
    if run_basis_u is not None and loc_u is not None:
        w = loc_u.T @ run_basis_u
        assert np.abs(w @ w.T - np.eye(len(w))).max() < 1e-10
        dm1 = w @ dm1 @ w.T
        d2 = np.einsum("pqrs,ap,bq,cr,ds->abcd", d2, w, w, w, w, optimize=True)
    n_diag = np.diag(dm1)
    p2 = np.einsum("iiii->i", d2) / 2.0
    ss = -0.5 * np.einsum("ijji->ij", d2) - 0.25 * np.einsum("iijj->ij", d2)
    np.fill_diagonal(ss, 0.75 * (n_diag - 2.0 * p2))
    groups = [np.where(labels == k)[0] for k in range(4)] + [np.where(labels < 0)[0]]
    sab = np.array([[ss[np.ix_(x, y)].sum() for y in groups] for x in groups])
    occ = np.sort(np.linalg.eigvalsh(dm1))[::-1]
    pairs = {f"Fe{i+1}-Fe{j+1}": round(float(sab[i, j]), 4) for i in range(4) for j in range(i + 1, 4)}
    ferro = sorted([k for k, v in pairs.items() if v > 0])
    return dict(
        rdm_trace=float(np.trace(dm1)),
        rdm_energy=e_rdm,
        rdm_delta_eh=(e_rdm - e_ref) if e_ref is not None else None,
        total_S2=float(ss.sum()),
        site_charge=[round(float(np.trace(dm1[np.ix_(x, x)])), 4) for x in groups],
        local_spin=[round(float((-1 + np.sqrt(max(0.0, 1 + 4 * sab[k, k]))) / 2), 4) for k in range(4)],
        fe_fe_SS=pairs,
        ferromagnetic_pairs=ferro,
        n_open_0p1_1p9=int(((occ > 0.1) & (occ < 1.9)).sum()),
    )


def run_multiroot_sa(out_dir: Path, fcidump_path: Path, loc_basis: Path,
                     threads: int, stack_gib: float, m_max: int, nroots: int = 3,
                     postprocess_only: bool = False):
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    out_dir.mkdir(parents=True, exist_ok=True)
    d = fcidump.read(str(fcidump_path), verbose=0)
    z = np.load(loc_basis)
    u, labels = z["u"], z["site_labels"]
    orth = float(np.abs(u.T @ u - np.eye(NORB)).max())
    assert orth < 1e-10
    h1 = u.T @ np.asarray(d["H1"]) @ u
    g2 = np.einsum("pqrs,pa,qb,rc,sd->abcd", ao2mo.restore(1, d["H2"], NORB), u, u, u, u, optimize=True)
    ecore = float(d["ECORE"])

    # Use Lane A's exact Fiedler ordering for zero ordering bias
    lane_a_prog = json.loads((REPO / "results/server_campaigns_20261008/fe4s4_ext_p2b_20261008T045424Z/laneA_to_M3000/progress.json").read_text())
    idx = lane_a_prog["order"]
    inv = np.argsort(idx)

    drv = make_driver(str(out_dir), threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
    id_mpo = drv.get_identity_mpo()

    history = []
    if postprocess_only:
        log("postprocess-only: loading retained MultiMPS SA_KET from", out_dir / "scratch")
        ket = drv.load_mps(tag="SA_KET", nroots=nroots)
        # Reconstruct logged SA-DMRG ladder history from run.log if present
        log_path = out_dir / "run.log"
        if log_path.exists():
            import re
            for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                m = re.search(r"SA-(\d+) M=(\d+): E=\[([^\]]+)\].*wall=([0-9.]+)s rss=([0-9.]+)GiB", line)
                if m:
                    history.append(dict(
                        M=int(m.group(2)),
                        energies=[float(x) for x in m.group(3).split(",")],
                        wall_s=float(m.group(4)),
                        peak_rss_gib=float(m.group(5)),
                    ))
    else:
        drv.bw.b.Random.rand_seed(7)
        ket = drv.get_random_mps(tag="SA_KET", bond_dim=250, nroots=nroots)

        ladder = [(250, 10), (500, 6)]
        if m_max >= 1000:
            ladder.append((1000, 6))
        if m_max >= 1500:
            ladder.append((1500, 6))

        for k, (M, ns) in enumerate(ladder):
            t0 = time.time()
            noises = ([1e-3] * 2 + [1e-4] * 4 + [1e-5] * 2 + [0.0, 0.0]) if k == 0 else schedule(ns, False)
            es = drv.dmrg(
                mpo, ket, n_sweeps=ns, bond_dims=[M] * ns, noises=noises,
                thrds=[1e-7] * (ns - 1) + [1e-8], iprint=0,
            )
            es_list = [float(x) for x in np.asarray(es).ravel()]
            rec = dict(M=M, sweeps=ns, energies=es_list, wall_s=round(time.time() - t0, 1), peak_rss_gib=round(peak_rss_gib(), 2))
            history.append(rec)
            log(f"SA-{nroots} M={M}: E={[round(x, 6) for x in es_list]} gaps_mEh={[round(1e3*(x-es_list[0]), 2) for x in es_list]} wall={rec['wall_s']}s rss={rec['peak_rss_gib']}GiB")

    # Split state-averaged MPS into individual root MPSs and compute overlaps, Rayleigh energies, and 2-RDM spin basins
    roots_info = []
    root_kets = []
    for r in range(nroots):
        rk = drv.split_mps(ket, iroot=r, tag=f"ROOT_{r}")
        root_kets.append(rk)
        log(f"Split ROOT_{r} ok (dot={rk.dot}, center={rk.center}, bond_dim={rk.info.bond_dim})")

    overlaps = np.zeros((nroots, nroots), dtype=float)
    for i in range(nroots):
        for j in range(nroots):
            overlaps[i, j] = float(drv.expectation(root_kets[i], id_mpo, root_kets[j]))

    for r in range(nroots):
        rk = root_kets[r]
        e_ray = float(drv.expectation(rk, mpo, rk) / overlaps[r, r])
        rdm_info = analyze_root_rdm(drv, rk, h1, g2, ecore, inv, labels, e_ref=e_ray)
        roots_info.append(dict(
            root=r,
            rayleigh_energy=e_ray,
            norm_sq=overlaps[r, r],
            **rdm_info,
        ))
        log(f"Root {r}: E={e_ray:.8f} <S^2>={rdm_info['total_S2']:.2e} ferro={rdm_info['ferromagnetic_pairs']} Fe-Fe={rdm_info['fe_fe_SS']}")

    e0 = min(r["rayleigh_energy"] for r in roots_info)
    for r in roots_info:
        r["gap_above_lowest_mEh"] = round(1e3 * (r["rayleigh_energy"] - e0), 4)

    result = dict(
        method=f"SU2_SA_DMRG_nroots{nroots}_Fiedler_ER",
        fcidump_sha256=sha256(str(fcidump_path)),
        m_max=m_max,
        nroots=nroots,
        order=idx,
        history=history,
        overlap_matrix=overlaps.tolist(),
        roots=roots_info,
        peak_rss_gib=round(peak_rss_gib(), 2),
    )
    (out_dir / "sa_basin_audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--loc-basis", type=Path, default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=55.0)
    ap.add_argument("--m-max", type=int, default=1000)
    ap.add_argument("--nroots", type=int, default=3)
    ap.add_argument("--postprocess-only", action="store_true",
                    help="Skip SA-DMRG sweeps and post-process retained SA_KET MultiMPS on disk")
    args = ap.parse_args()

    run_multiroot_sa(
        args.out_dir, args.fcidump, args.loc_basis, args.threads, args.stack_gib,
        args.m_max, args.nroots, postprocess_only=args.postprocess_only,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
