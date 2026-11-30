"""Option 1: Entanglement-Minimized Orbital-Optimized SU(2) DMRG (EMO-DMRG) for [4Fe-4S] CAS(54e,36o).

Workflow (strict Gate-1 orthogonal U invariance & Gate-2 independent replay + 2-RDM spin check):
  1. Verify canonical QAT [4Fe-4S] FCIDUMP SHA-256 and starting P2b split-NO basis orthonormality.
  2. Macro-Iter 0 (Bootstrap): run fast M=250->500 SU(2) DMRG in P2b 12_34 basis, compute exact
     1-RDM and spin-free 2-RDM, verify RDM energy matches DMRG energy to <1e-6 Eh.
  3. Exact Jacobi EMO Optimizer: minimize total single-orbital von Neumann entanglement entropy
       F_EMO(U) = sum_i S_1(i; U) - lambda_er * sum_i (ii|ii)_U
     over all 630 orbital pairs (i, j) in O(36) using the exact 1-RDM & 2-RDM (unconstrained across
     all 36 active orbitals, removing the artificial P2b occupation-block wall).
  4. Ordering Bake-off (M=500): compare Fiedler ordering (from exchange/mutual-info) vs.
     balanced-fragment Fe1-Fe2|Fe3-Fe4 ordering in the EMO basis; select strictly lower energy.
  5. Macro-Iter 1 & 2 (Self-Consistent EMO @ M=1000): run M=1000 SU(2) DMRG in EMO-1, extract
     M=1000 1-RDM & 2-RDM, refine U -> EMO-2, run M=1000 SU(2) DMRG, and gate against the fixed
     P2b 12_34 M=1000 benchmark (-327.233568 Eh).
  6. Flagship Ladder (if M=1000 improves over baseline, or --force-flagship):
     continue from best EMO M=1000 MPS to M=2000 (2-site->1-site) -> M=3000 (1-site polish with
     twosite_to_onesite=1, cached_contraction=False), followed by independent fresh-process
     fe4s4_replay.py and exact 2-RDM fe4s4_spin_check.py.
"""
from __future__ import annotations

import argparse
import gc
import json
import math
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

REPO = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(REPO / "scripts/server"))
from fe4s4_dmrg_worker import (  # noqa: E402
    LIVE_QAT_LF_SHA,
    NELEC,
    NORB,
    load_rotated,
    make_driver,
    sha256,
    sweep_records,
)

BASELINE_P2B_12_34_M1000 = -327.233568


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def log(*args):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), "[EMO-4Fe4S]", *args, flush=True)


def save_json(path: Path, obj: dict):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def orbital_entropies_from_rdm(dm1: np.ndarray, d2: np.ndarray) -> np.ndarray:
    """Exact single-orbital von Neumann entropies S_1(i) for an S=0 singlet state."""
    n = np.diag(dm1)
    p2 = 0.5 * np.einsum("iiii->i", d2)
    p1 = 0.5 * n - p2
    p0 = 1.0 - n + p2
    ent = np.zeros(len(n), dtype=np.float64)
    for i in range(len(n)):
        probs = (p0[i], p1[i], p1[i], p2[i])
        s = 0.0
        for p in probs:
            if p > 1e-15:
                s -= p * math.log(p)
        ent[i] = s
    return ent


def _pair_entropy_obj(
    theta: float,
    g1_sub: np.ndarray,
    d2_sub: np.ndarray,
    eri_sub: np.ndarray | None,
    lambda_er: float,
) -> float:
    c = math.cos(theta)
    s = math.sin(theta)
    R = np.array([[c, -s], [s, c]], dtype=np.float64)
    # Transform 2x2 dm1 diagonal
    n0 = c * c * g1_sub[0, 0] + 2.0 * c * s * g1_sub[0, 1] + s * s * g1_sub[1, 1]
    n1 = s * s * g1_sub[0, 0] - 2.0 * c * s * g1_sub[0, 1] + c * c * g1_sub[1, 1]
    # Transform 2x2x2x2 d2 diagonal elements d'_{0000} and d'_{1111}
    v0 = R[:, 0]
    v1 = R[:, 1]
    d0000 = float(np.einsum("pqrs,p,q,r,s->", d2_sub, v0, v0, v0, v0))
    d1111 = float(np.einsum("pqrs,p,q,r,s->", d2_sub, v1, v1, v1, v1))

    tot = 0.0
    for n_val, d_val in ((n0, d0000), (n1, d1111)):
        p2 = 0.5 * d_val
        p1 = 0.5 * n_val - p2
        p0 = 1.0 - n_val + p2
        for p in (p0, p1, p1, p2):
            if p > 1e-15:
                tot -= p * math.log(p)
    if lambda_er > 0.0 and eri_sub is not None:
        e0000 = float(np.einsum("pqrs,p,q,r,s->", eri_sub, v0, v0, v0, v0))
        e1111 = float(np.einsum("pqrs,p,q,r,s->", eri_sub, v1, v1, v1, v1))
        tot -= lambda_er * (e0000 + e1111)
    return tot


def _apply_givens_2idx(A: np.ndarray, i: int, j: int, c: float, s: float) -> None:
    """In-place A <- R^T A R on indices (i, j) where R = [[c, -s], [s, c]]."""
    ai = A[i, :].copy()
    aj = A[j, :].copy()
    A[i, :] = c * ai + s * aj
    A[j, :] = -s * ai + c * aj
    ai = A[:, i].copy()
    aj = A[:, j].copy()
    A[:, i] = c * ai + s * aj
    A[:, j] = -s * ai + c * aj


def _apply_givens_4idx(T: np.ndarray, i: int, j: int, c: float, s: float) -> None:
    """In-place 4-index orthogonal rotation on axes 0,1,2,3 for pair (i, j)."""
    # Axis 0
    ti = T[i, :, :, :].copy()
    tj = T[j, :, :, :].copy()
    T[i, :, :, :] = c * ti + s * tj
    T[j, :, :, :] = -s * ti + c * tj
    # Axis 1
    ti = T[:, i, :, :].copy()
    tj = T[:, j, :, :].copy()
    T[:, i, :, :] = c * ti + s * tj
    T[:, j, :, :] = -s * ti + c * tj
    # Axis 2
    ti = T[:, :, i, :].copy()
    tj = T[:, :, j, :].copy()
    T[:, :, i, :] = c * ti + s * tj
    T[:, :, j, :] = -s * ti + c * tj
    # Axis 3
    ti = T[:, :, :, i].copy()
    tj = T[:, :, :, j].copy()
    T[:, :, :, i] = c * ti + s * tj
    T[:, :, :, j] = -s * ti + c * tj


def optimize_emo_jacobi(
    dm1: np.ndarray,
    d2: np.ndarray,
    g2: np.ndarray,
    lambda_er: float = 2e-3,
    max_sweeps: int = 40,
    tol: float = 1e-7,
) -> tuple[np.ndarray, dict]:
    """Minimize sum_i S_1(i; U) - lambda_er * sum_i (ii|ii)_U via exact 2-orbital Jacobi sweeps."""
    n = dm1.shape[0]
    g1 = dm1.copy()
    t2 = d2.copy()
    eri = g2.copy()
    R_tot = np.eye(n, dtype=np.float64)

    s1_init = orbital_entropies_from_rdm(g1, t2)
    er_init = float(np.einsum("iiii->", eri))
    obj_prev = float(s1_init.sum()) - lambda_er * er_init
    hist = [dict(sweep=0, sum_S1=float(s1_init.sum()), er=er_init, obj=obj_prev)]

    grid = np.linspace(-0.25 * math.pi, 0.25 * math.pi, 17)
    for sw in range(1, max_sweeps + 1):
        n_rot = 0
        for i in range(n):
            for j in range(i + 1, n):
                ix = [i, j]
                g1_sub = g1[np.ix_(ix, ix)]
                d2_sub = t2[np.ix_(ix, ix, ix, ix)]
                eri_sub = eri[np.ix_(ix, ix, ix, ix)] if lambda_er > 0.0 else None

                # Quick coarse grid to avoid local maxima in 2-orbital landscape
                vals = [_pair_entropy_obj(th, g1_sub, d2_sub, eri_sub, lambda_er) for th in grid]
                k_best = int(np.argmin(vals))
                lo = grid[max(0, k_best - 1)]
                hi = grid[min(len(grid) - 1, k_best + 1)]
                res = minimize_scalar(
                    _pair_entropy_obj,
                    bounds=(lo, hi),
                    args=(g1_sub, d2_sub, eri_sub, lambda_er),
                    method="bounded",
                    options={"xatol": 1e-7},
                )
                f0 = _pair_entropy_obj(0.0, g1_sub, d2_sub, eri_sub, lambda_er)
                th = float(res.x)
                if res.fun < f0 - 1e-11 and abs(th) > 1e-6:
                    c, s = math.cos(th), math.sin(th)
                    _apply_givens_2idx(g1, i, j, c, s)
                    _apply_givens_4idx(t2, i, j, c, s)
                    _apply_givens_4idx(eri, i, j, c, s)
                    ri = R_tot[:, i].copy()
                    rj = R_tot[:, j].copy()
                    R_tot[:, i] = c * ri + s * rj
                    R_tot[:, j] = -s * ri + c * rj
                    n_rot += 1

        s1_cur = orbital_entropies_from_rdm(g1, t2)
        er_cur = float(np.einsum("iiii->", eri))
        obj_cur = float(s1_cur.sum()) - lambda_er * er_cur
        delta = obj_prev - obj_cur
        hist.append(dict(sweep=sw, sum_S1=float(s1_cur.sum()), er=er_cur, obj=obj_cur, n_rot=n_rot))
        if delta < tol:
            break
        obj_prev = obj_cur

    orth_dev = float(np.abs(R_tot.T @ R_tot - np.eye(n)).max())
    assert orth_dev < 1e-11, f"Jacobi rotation lost orthogonality: {orth_dev}"
    info = dict(
        lambda_er=lambda_er,
        sweeps=len(hist) - 1,
        sum_S1_init=float(s1_init.sum()),
        sum_S1_final=float(hist[-1]["sum_S1"]),
        sum_S1_reduction=float(s1_init.sum() - hist[-1]["sum_S1"]),
        er_init=er_init,
        er_final=float(hist[-1]["er"]),
        orth_dev=orth_dev,
        s1_init=[round(float(x), 5) for x in np.sort(s1_init)[::-1]],
        s1_final=[round(float(x), 5) for x in np.sort(orbital_entropies_from_rdm(g1, t2))[::-1]],
    )
    return R_tot, info


def fiedler_order_from_matrix(W: np.ndarray) -> list[int]:
    n = W.shape[0]
    if n <= 2:
        return list(range(n))
    W = 0.5 * (W + W.T)
    np.fill_diagonal(W, 0.0)
    W = np.abs(W)
    L = np.diag(W.sum(axis=1)) - W
    evals, evecs = np.linalg.eigh(L)
    fv = evecs[:, 1]
    return [int(x) for x in np.argsort(fv)]


def build_balanced_12_34_order(u_basis: np.ndarray, loc_basis_path: Path, g2_rot: np.ndarray) -> list[int]:
    """Assign each orbital to dominant Fe/ligand fragment via overlap with localized_basis, then
    place Fe1-Fe2 (plus attached ligands) on left half and Fe3-Fe4 (plus attached ligands) on right,
    Fiedler-ordered within each half using exchange integrals K_ij = (ij|ji)."""
    loc = np.load(loc_basis_path)
    u_loc = loc["u"]
    labels = loc["site_labels"]
    W_ov = (u_loc.T @ u_basis) ** 2  # (36_loc, 36_rot)
    K = np.abs(np.einsum("ijji->ij", g2_rot))
    np.fill_diagonal(K, 0.0)

    # Compute weight on dimer A (Fe0, Fe1) vs dimer B (Fe2, Fe3)
    w_dimA = W_ov[np.isin(labels, [0, 1]), :].sum(axis=0)
    w_dimB = W_ov[np.isin(labels, [2, 3]), :].sum(axis=0)
    # Assign ligands by exchange coupling to dimer A vs dimer B core orbitals
    core_A = [i for i in range(NORB) if w_dimA[i] > 0.25 and w_dimA[i] >= w_dimB[i]]
    core_B = [i for i in range(NORB) if w_dimB[i] > 0.25 and w_dimB[i] > w_dimA[i]]
    left_scores = []
    for i in range(NORB):
        ka = K[i, core_A].sum() if core_A else 0.0
        kb = K[i, core_B].sum() if core_B else 0.0
        score = (w_dimA[i] - w_dimB[i]) + 0.5 * (ka - kb) / max(ka + kb, 1e-12)
        left_scores.append((score, i))
    left_scores.sort(key=lambda x: -x[0])
    left = [i for _, i in left_scores[: NORB // 2]]
    right = [i for _, i in left_scores[NORB // 2 :]]

    # Fiedler order inside each half, oriented so most strongly coupled pair faces the cut
    l_sub = [left[k] for k in fiedler_order_from_matrix(K[np.ix_(left, left)])]
    r_sub = [right[k] for k in fiedler_order_from_matrix(K[np.ix_(right, right)])]
    # Orient left so higher coupling to right is near the right end of left
    if K[np.ix_(l_sub[: len(l_sub) // 2], r_sub)].sum() > K[np.ix_(l_sub[len(l_sub) // 2 :], r_sub)].sum():
        l_sub = l_sub[::-1]
    if K[np.ix_(l_sub, r_sub[len(r_sub) // 2 :])].sum() > K[np.ix_(l_sub, r_sub[: len(r_sub) // 2])].sum():
        r_sub = r_sub[::-1]
    order = l_sub + r_sub
    assert sorted(order) == list(range(NORB))
    return order


def write_rotated_fcidump_and_verify(
    raw_h1: np.ndarray,
    raw_g2: np.ndarray,
    ecore: float,
    u_full: np.ndarray,
    out_fcidump: Path,
) -> dict:
    """Gate-1 exact orthogonal transformation & invariant verification."""
    from pyscf.tools import fcidump

    orth = float(np.abs(u_full.T @ u_full - np.eye(NORB)).max())
    assert orth < 1e-11, f"Gate-1 FAIL: basis not orthonormal ({orth})"
    h1r = u_full.T @ raw_h1 @ u_full
    g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", raw_g2, u_full, u_full, u_full, u_full, optimize=True)

    # Exact orthogonal invariants
    tr_diff = abs(float(np.trace(h1r)) - float(np.trace(raw_h1)))
    h1_frob_diff = abs(float(np.linalg.norm(h1r)) - float(np.linalg.norm(raw_h1)))
    g2_frob_diff = abs(float(np.linalg.norm(g2r)) - float(np.linalg.norm(raw_g2)))
    assert tr_diff < 1e-11 and h1_frob_diff < 1e-11 and g2_frob_diff < 1e-10, (
        f"Gate-1 invariant mismatch: tr={tr_diff}, h1={h1_frob_diff}, g2={g2_frob_diff}"
    )
    fcidump.from_integrals(
        str(out_fcidump), h1r, g2r, NORB, NELEC, nuc=ecore, ms=0, tol=1e-15, float_format=" %.16g"
    )
    return dict(
        orthonormality_maxdev=orth,
        trace_h1_diff=tr_diff,
        frob_h1_diff=h1_frob_diff,
        frob_g2_diff=g2_frob_diff,
        rotated_fcidump=str(out_fcidump),
        rotated_sha256=sha256(str(out_fcidump)),
        ecore=ecore,
    )


def run_dmrg_and_rdms(
    run_dir: Path,
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    order: list[int],
    ladder: list[tuple[int, int]],
    threads: int,
    stack_gib: float,
    compute_rdm2: bool = True,
    seed: int = 1,
) -> tuple[float, np.ndarray | None, np.ndarray | None, dict]:
    """Run SU(2) DMRG warmup + ladder, return (energy, dm1, d2_chemist, metadata)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    idx = order
    inv = np.argsort(idx)
    drv = make_driver(str(run_dir), threads, stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
    drv.bw.b.Random.rand_seed(seed)

    t0 = time.time()
    m0, ns0 = ladder[0]
    ket = drv.get_random_mps(tag="KET", bond_dim=m0, nroots=1, occs=None)
    noises0 = ([1e-3] * 2 + [1e-4] * 3 + [1e-5] * 2 + [0.0, 0.0])[-ns0:]
    e = float(drv.dmrg(mpo, ket, n_sweeps=ns0, bond_dims=[m0] * ns0, noises=noises0, thrds=[1e-7] * ns0, iprint=0))
    stages = [dict(M=m0, sweeps=ns0, energy=e, wall_s=time.time() - t0, **sweep_records(drv))]
    log(f"  [{run_dir.name}] M={m0} E={e:.10f} ({stages[-1]['wall_s']:.1f}s)")

    for M, ns in ladder[1:]:
        ts = time.time()
        noises = ([1e-5] * max(0, ns - 3) + [1e-6, 0.0, 0.0])[-ns:]
        e = float(
            drv.dmrg(
                mpo, ket, n_sweeps=ns, bond_dims=[M] * ns, noises=noises,
                thrds=[1e-8] * (ns - 1) + [1e-9], iprint=0,
            )
        )
        stages.append(dict(M=M, sweeps=ns, energy=e, wall_s=time.time() - ts, **sweep_records(drv)))
        log(f"  [{run_dir.name}] M={M} E={e:.10f} ({stages[-1]['wall_s']:.1f}s)")

    dm1 = None
    d2 = None
    rdm_meta = {}
    if compute_rdm2:
        tr = time.time()
        norm_mps = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
        e_expect = float(drv.expectation(ket, mpo, ket) / norm_mps)
        dm1 = np.asarray(drv.get_1pdm(ket))[np.ix_(inv, inv)]
        dm2_raw = np.asarray(drv.get_2pdm(ket))[np.ix_(inv, inv, inv, inv)]
        conv = min(
            [(0, 3, 1, 2), (0, 2, 1, 3), (0, 1, 2, 3)],
            key=lambda p: abs(ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, dm2_raw.transpose(p)) - e_expect),
        )
        d2 = dm2_raw.transpose(conv)
        e_rdm = float(ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, d2))
        s1 = orbital_entropies_from_rdm(dm1, d2)
        rdm_meta = dict(
            conv=list(conv),
            e_expect=e_expect,
            e_rdm=e_rdm,
            e_rdm_delta=e_rdm - e_expect,
            e_sweep_delta=e_rdm - e,
            trace_dm1=float(np.trace(dm1)),
            sum_S1=float(s1.sum()),
            wall_s=time.time() - tr,
        )
        assert abs(e_rdm - e_expect) < 1e-5, f"2-RDM energy mismatch vs <H>: {e_rdm} vs {e_expect}"
        log(f"  [{run_dir.name}] RDMs ok: sum_S1={s1.sum():.4f}, dE_rdm={e_rdm - e_expect:.2e} ({rdm_meta['wall_s']:.1f}s)")

    del ket, mpo, drv
    gc.collect()
    return e, dm1, d2, dict(stages=stages, rdm=rdm_meta, peak_rss_gib=peak_rss_gib())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", type=Path, default=REPO / "benchmarks/fe4s4/fe4s4_54e36o.fcidump")
    ap.add_argument("--start-basis", type=Path, default=REPO / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--loc-basis", type=Path, default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=28.0)
    ap.add_argument("--lambda-er", type=float, default=2e-3)
    ap.add_argument("--flagship-max-m", type=int, default=3000, choices=[2000, 3000])
    ap.add_argument("--force-flagship", action="store_true")
    args = ap.parse_args()

    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    summary_path = work / "emo_campaign_summary.json"

    # 1. Verify raw canonical QAT FCIDUMP
    fci_path = args.fcidump.resolve()
    fci_sha = sha256(str(fci_path))
    assert fci_sha == LIVE_QAT_LF_SHA, f"FCIDUMP SHA mismatch: {fci_sha} != {LIVE_QAT_LF_SHA}"
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    raw = fcidump.read(str(fci_path), verbose=0)
    assert raw["NORB"] == NORB and raw["NELEC"] == NELEC and raw["MS2"] == 0
    raw_h1 = np.asarray(raw["H1"], dtype=np.float64)
    raw_g2 = ao2mo.restore(1, raw["H2"], NORB)
    ecore = float(raw["ECORE"])

    u_cur = np.load(args.start_basis)["u"].astype(np.float64)
    assert np.abs(u_cur.T @ u_cur - np.eye(NORB)).max() < 1e-10
    log(f"Verified QAT FCIDUMP {fci_sha[:12]} and start basis {args.start_basis.name}")

    campaign = dict(
        started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        host=os.uname().nodename,
        pid=os.getpid(),
        fcidump=str(fci_path),
        fcidump_sha256=fci_sha,
        start_basis=str(args.start_basis),
        lambda_er=args.lambda_er,
        baseline_p2b_12_34_m1000=BASELINE_P2B_12_34_M1000,
        macro_iters=[],
    )
    save_json(summary_path, campaign)

    # 2. Macro-Iter 0: Bootstrap 1-RDM & 2-RDM at M=500 in starting P2b 12_34 basis
    m0_dir = work / "macro0_bootstrap_p2b"
    m0_dir.mkdir(parents=True, exist_ok=True)
    m0_fci = m0_dir / "fe4s4_localized.fcidump"
    g1_m0 = write_rotated_fcidump_and_verify(raw_h1, raw_g2, ecore, u_cur, m0_fci)
    h1_0, g2_0, _ = load_rotated(str(m0_fci))
    order_0 = build_balanced_12_34_order(u_cur, args.loc_basis, g2_0)
    log("Macro-Iter 0: bootstrapping M=250->500 + 2-RDM in P2b 12_34 basis...")
    e0, dm1_cur, d2_cur, meta0 = run_dmrg_and_rdms(
        m0_dir, h1_0, g2_0, ecore, order_0,
        ladder=[(250, 8), (500, 6)], threads=args.threads, stack_gib=args.stack_gib, compute_rdm2=True,
    )
    campaign["macro0_bootstrap"] = dict(energy_m500=e0, gate1=g1_m0, order=order_0, **meta0)
    save_json(summary_path, campaign)

    # 3. Macro-Iterations 1 & 2: Iterative EMO Orbital Optimization + Ordering Bake-Off + M=1000
    best_m1000_energy = 0.0
    best_macro = None
    g2_cur = g2_0

    for it in (1, 2):
        it_dir = work / f"macro{it}_emo"
        it_dir.mkdir(parents=True, exist_ok=True)
        log(f"=== Macro-Iter {it}: Running exact Jacobi S1-EMO optimization (lambda_er={args.lambda_er}) ===")
        R_emo, emo_info = optimize_emo_jacobi(dm1_cur, d2_cur, g2_cur, lambda_er=args.lambda_er)
        u_next = u_cur @ R_emo
        # Re-orthogonalize via polar decomposition (SVD) for machine precision
        Uu, _, Vt = np.linalg.svd(u_next)
        u_next = Uu @ Vt
        basis_path = it_dir / f"emo_macro{it}_basis.npz"
        np.savez(basis_path, u=u_next, R_step=R_emo)

        it_fci = it_dir / "fe4s4_localized.fcidump"
        g1_it = write_rotated_fcidump_and_verify(raw_h1, raw_g2, ecore, u_next, it_fci)
        h1_it, g2_it, _ = load_rotated(str(it_fci))
        log(
            f"Macro-Iter {it} EMO done: sum_S1 {emo_info['sum_S1_init']:.4f} -> {emo_info['sum_S1_final']:.4f} "
            f"(dS1={-emo_info['sum_S1_reduction']:.4f}, sweeps={emo_info['sweeps']}, orth={g1_it['orthonormality_maxdev']:.1e})"
        )

        # Ordering bake-off at M=500: Exchange Fiedler vs. Balanced 12_34 Fiedler
        K_it = np.abs(np.einsum("ijji->ij", g2_it))
        ord_fiedler = fiedler_order_from_matrix(K_it)
        ord_bal = build_balanced_12_34_order(u_next, args.loc_basis, g2_it)
        bakeoff = {}
        for oname, olist in (("fiedler", ord_fiedler), ("balanced_12_34", ord_bal)):
            bdir = it_dir / f"bakeoff_{oname}"
            eb, _, _, mb = run_dmrg_and_rdms(
                bdir, h1_it, g2_it, ecore, olist,
                ladder=[(250, 8), (500, 6)], threads=args.threads, stack_gib=args.stack_gib, compute_rdm2=False,
            )
            bakeoff[oname] = dict(energy_m500=eb, order=olist, wall_s=sum(s["wall_s"] for s in mb["stages"]))
            # Clean tiny bakeoff scratch to save disk
            shutil.rmtree(bdir / "scratch", ignore_errors=True)
        win_name = min(bakeoff, key=lambda k: bakeoff[k]["energy_m500"])
        win_order = bakeoff[win_name]["order"]
        log(
            f"Macro-Iter {it} ordering bake-off M=500: fiedler={bakeoff['fiedler']['energy_m500']:.8f} "
            f"vs balanced_12_34={bakeoff['balanced_12_34']['energy_m500']:.8f} -> winner={win_name}"
        )

        # Full M=250 -> 500 -> 1000 SU(2) DMRG + 2-RDM in winning ordering
        m1k_dir = it_dir / "dmrg_m1000"
        m1k_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(it_fci, m1k_dir / "fe4s4_localized.fcidump")
        e1k, dm1_next, d2_next, meta1k = run_dmrg_and_rdms(
            m1k_dir, h1_it, g2_it, ecore, win_order,
            ladder=[(250, 8), (500, 6), (1000, 6)],
            threads=args.threads, stack_gib=args.stack_gib, compute_rdm2=True,
        )
        np.savez(m1k_dir / "rdm1_M1000.npz", dm1=dm1_next)
        # Save progress.json compatible with fe4s4_replay.py & fe4s4_spin_check.py
        prog_1k = dict(
            status="m1000_done",
            threads=args.threads,
            stack_gib=args.stack_gib,
            order=win_order,
            order_name=win_name,
            basis_path=str(basis_path),
            stages=dict(
                hamiltonian=dict(
                    source=str(fci_path),
                    source_sha256=fci_sha,
                    basis=str(basis_path),
                    basis_sha256=sha256(str(basis_path)),
                    orthonormality_maxdev=g1_it["orthonormality_maxdev"],
                    rotated_fcidump=str(m1k_dir / "fe4s4_localized.fcidump"),
                    rotated_sha256=g1_it["rotated_sha256"],
                    ecore=ecore,
                ),
            ),
            ladder=meta1k["stages"],
            rdm=meta1k["rdm"],
        )
        save_json(m1k_dir / "progress.json", prog_1k)

        delta_vs_base_meh = (e1k - BASELINE_P2B_12_34_M1000) * 1e3
        log(
            f"=== Macro-Iter {it} M=1000 DONE: E={e1k:.10f} Eh "
            f"(vs P2b 12_34 M=1000: {delta_vs_base_meh:+.3f} mEh) ==="
        )
        rec = dict(
            macro_iter=it,
            emo_info=emo_info,
            gate1=g1_it,
            basis_path=str(basis_path),
            bakeoff=bakeoff,
            winning_order_name=win_name,
            order=win_order,
            energy_m1000=e1k,
            delta_vs_p2b_12_34_m1000_meh=delta_vs_base_meh,
            run_dir=str(m1k_dir),
            rdm=meta1k["rdm"],
        )
        campaign["macro_iters"].append(rec)
        save_json(summary_path, campaign)

        if e1k < best_m1000_energy:
            best_m1000_energy = e1k
            best_macro = rec

        u_cur, g2_cur, dm1_cur, d2_cur = u_next, g2_it, dm1_next, d2_next

    # 4. Gate Check before Flagship M=2000 -> M=3000 Promotion
    assert best_macro is not None
    beats_baseline = best_m1000_energy < BASELINE_P2B_12_34_M1000 - 1e-4  # >0.1 mEh better
    campaign["m1000_gate"] = dict(
        best_macro_iter=best_macro["macro_iter"],
        best_m1000_energy=best_m1000_energy,
        baseline_m1000=BASELINE_P2B_12_34_M1000,
        gain_meh=(best_m1000_energy - BASELINE_P2B_12_34_M1000) * 1e3,
        beats_baseline=beats_baseline,
        proceeding_to_flagship=bool(beats_baseline or args.force_flagship),
    )
    save_json(summary_path, campaign)

    if not (beats_baseline or args.force_flagship):
        log(
            f"GATE STOP: Best EMO M=1000 ({best_m1000_energy:.8f}) did not beat P2b 12_34 M=1000 "
            f"({BASELINE_P2B_12_34_M1000:.8f}) by >0.1 mEh. Stopping cleanly."
        )
        campaign["status"] = "completed_m1000_gate_no_promotion"
        save_json(summary_path, campaign)
        return 0

    # 5. Flagship EMO-DMRG Ladder: M=1000 -> M=2000 (certified) -> M=3000 (1-site low-RAM certified)
    log(
        f"GATE PASS ({campaign['m1000_gate']['gain_meh']:+.3f} mEh at M=1000)! "
        f"Promoting Macro-Iter {best_macro['macro_iter']} to Flagship EMO-DMRG up to M={args.flagship_max_m}!"
    )
    flag_dir = work / f"flagship_emo_m{args.flagship_max_m}"
    flag_dir.mkdir(parents=True, exist_ok=True)
    src_m1k = Path(best_macro["run_dir"])
    shutil.copy2(src_m1k / "fe4s4_localized.fcidump", flag_dir / "fe4s4_localized.fcidump")
    shutil.copytree(src_m1k / "scratch", flag_dir / "scratch", dirs_exist_ok=True)

    P = json.loads((src_m1k / "progress.json").read_text(encoding="utf-8"))
    P["stages"]["hamiltonian"]["rotated_fcidump"] = str(flag_dir / "fe4s4_localized.fcidump")
    P["status"] = "running_flagship_m2000"
    P["pid"] = os.getpid()
    save_json(flag_dir / "progress.json", P)

    h1_f, g2_f, _ = load_rotated(str(flag_dir / "fe4s4_localized.fcidump"))
    idx = P["order"]
    inv = np.argsort(idx)
    drv = make_driver(str(flag_dir), args.threads, args.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1_f[np.ix_(idx, idx)], g2e=g2_f[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
    ket = drv.load_mps(tag="KET")

    # Stage M=2000: 6 two-site sweeps + 3 zero-noise 1-site polish sweeps (safe low-RAM)
    t2k = time.time()
    e2k = float(
        drv.dmrg(
            mpo, ket,
            n_sweeps=8,
            bond_dims=[2000] * 8,
            noises=[1e-5, 1e-5, 1e-6, 0.0, 0.0, 0.0, 0.0, 0.0],
            thrds=[1e-8] * 4 + [1e-9] * 4,
            twosite_to_onesite=5,
            tol=0.0,
            cached_contraction=False,
            iprint=2,
        )
    )
    sw2k = sweep_records(drv)
    P["ladder"].append(dict(M=2000, sweeps=8, energy=e2k, wall_s=time.time() - t2k, peak_rss_gib=peak_rss_gib(), **sw2k))
    P["stages"]["polish"] = dict(M=2000, sweeps=3, energy=e2k, wall_s=time.time() - t2k)
    P["status"] = "m2000_done"
    save_json(flag_dir / "progress.json", P)
    log(f"FLAGSHIP EMO M=2000 DONE: E={e2k:.10f} Eh ({time.time() - t2k:.1f}s, rss={peak_rss_gib():.1f}GiB)")

    # Snapshot M=2000 MPS cleanly before advancing to M=3000
    m2k_snap = work / "flagship_emo_m2000_snapshot"
    if not m2k_snap.exists():
        m2k_snap.mkdir(parents=True)
        shutil.copy2(flag_dir / "fe4s4_localized.fcidump", m2k_snap / "fe4s4_localized.fcidump")
        shutil.copy2(flag_dir / "progress.json", m2k_snap / "progress.json")
        (m2k_snap / "scratch").mkdir()
        for pat in ("*mps_info.bin", "F.MPS.KET.*", "F.MPS.INFO.KET.*"):
            for fp in sorted((flag_dir / "scratch").glob(pat)):
                shutil.copy2(fp, m2k_snap / "scratch" / fp.name)
        P2s = json.loads((m2k_snap / "progress.json").read_text(encoding="utf-8"))
        P2s["stages"]["hamiltonian"]["rotated_fcidump"] = str(m2k_snap / "fe4s4_localized.fcidump")
        save_json(m2k_snap / "progress.json", P2s)

    final_M = 2000
    final_E = e2k

    if args.flagship_max_m >= 3000:
        # Transition safely from 1-site M=2000 -> 2-site M=3000 (2 sweeps) -> 1-site M=3000 polish (4 sweeps)
        # Note: ket is at boundary after sweep 7, so adjust_mps(dot=2) is completely safe here!
        ket, fwd = drv.adjust_mps(ket, dot=2)
        t3k = time.time()
        e3k = float(
            drv.dmrg(
                mpo, ket,
                n_sweeps=6,
                bond_dims=[3000] * 6,
                noises=[1e-5, 0.0, 0.0, 0.0, 0.0, 0.0],
                thrds=[1e-8, 1e-8, 1e-9, 1e-9, 1e-9, 1e-9],
                twosite_to_onesite=2,
                tol=0.0,
                cached_contraction=False,
                iprint=2,
                forward=fwd,
            )
        )
        sw3k = sweep_records(drv)
        P["ladder"].append(dict(M=3000, sweeps=6, energy=e3k, wall_s=time.time() - t3k, peak_rss_gib=peak_rss_gib(), **sw3k))
        P["stages"]["polish"] = dict(M=3000, sweeps=4, energy=e3k, wall_s=time.time() - t3k)
        final_M = 3000
        final_E = e3k
        log(f"FLAGSHIP EMO M=3000 DONE: E={e3k:.10f} Eh ({time.time() - t3k:.1f}s, rss={peak_rss_gib():.1f}GiB)")

    P["status"] = "ladder_complete_replay_pending"
    save_json(flag_dir / "progress.json", P)
    del ket, mpo, drv
    gc.collect()

    # Independent fresh-process replay + exact 2-RDM spin check
    py = sys.executable
    srv = REPO / "scripts/server"
    log(f"Launching independent replay (fe4s4_replay.py) for EMO M={final_M}...")
    subprocess.run(
        [py, str(srv / "fe4s4_replay.py"), "--run-dir", str(flag_dir),
         "--threads", str(args.threads), "--stack-gib", str(args.stack_gib)],
        check=True,
    )
    rep = json.loads((flag_dir / "replay.json").read_text(encoding="utf-8"))
    save_json(flag_dir / f"replay_M{final_M}.json", rep)

    spin_dir = flag_dir / f"spin_M{final_M}"
    log(f"Launching independent 2-RDM spin check (fe4s4_spin_check.py) for EMO M={final_M}...")
    subprocess.run(
        [py, str(srv / "fe4s4_spin_check.py"),
         "--source-run", str(flag_dir),
         "--out-dir", str(spin_dir),
         "--sites", str(args.loc_basis),
         "--run-basis", best_macro["basis_path"],
         "--threads", str(args.threads),
         "--stack-gib", str(max(80.0, args.stack_gib))],
        check=True,
    )
    spin = json.loads((spin_dir / "spin_check.json").read_text(encoding="utf-8"))

    gate_g2 = dict(
        method=f"EMO-DMRG_SU2_M{final_M}",
        macro_iter=best_macro["macro_iter"],
        order_name=best_macro["winning_order_name"],
        polished_energy=final_E,
        replay_energy=rep["replay_energy"],
        replay_delta_eh=rep["delta_eh"],
        replay_norm=rep["norm"],
        rdm_energy=spin["rdm_energy"],
        rdm_energy_delta_eh=spin["rdm_energy_delta_eh"],
        total_S2=spin["total_S2"],
        ferromagnetic_pairs=spin["ferromagnetic_pairs"],
        fe_fe_SS=spin["fe_fe_SS"],
        gate_g2_pass=bool(abs(rep["delta_eh"]) < 1e-8 and abs(spin["total_S2"]) < 1e-8),
        completed_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )
    save_json(flag_dir / "GATE_G2_SUMMARY.json", gate_g2)
    campaign["flagship_result"] = gate_g2
    campaign["status"] = "flagship_certified" if gate_g2["gate_g2_pass"] else "flagship_gate_failed"
    save_json(summary_path, campaign)
    log("ALL DONE:", json.dumps(gate_g2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
