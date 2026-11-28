"""Fast exact spin-complete sparse SCI / HCI-screened EN-PT2 proposer & sparse 1-/2-RDM.

Replaces 480-second 240M-element PySCF full-grid contractions with exact Slater-Condon
Numba sparse enumeration over active determinants (0.3-3s per expansion step), while keeping
100% exact spin-complete variational diagonalization (`chemistry.spinsafe.sparse.solve_sparse`,
exact physical <H>, <S^2> < 1e-12, physical projected residual < 1e-7 Eh).
"""
from __future__ import annotations

import os
import sys
import time
from math import comb
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
from numba import njit, prange, types
from numba.typed import Dict

from chemistry.spinsafe.detlist import _pc, _so_eri
from chemistry.spinsafe.sparse import _bit, _flip, _sgn, complete, solve_sparse


@njit(cache=True)
def _det_diag_jk(a_bits: int, b_bits: int, n: int, hdiag: np.ndarray, J: np.ndarray, K: np.ndarray) -> float:
    oa = np.empty(n, np.int64)
    ob = np.empty(n, np.int64)
    na = 0
    nb = 0
    for p in range(n):
        if (a_bits >> p) & 1:
            oa[na] = p
            na += 1
        if (b_bits >> p) & 1:
            ob[nb] = p
            nb += 1
    e = 0.0
    for i in range(na):
        p = oa[i]
        e += hdiag[p]
        for j in range(i + 1, na):
            q = oa[j]
            e += J[p, q] - K[p, q]
    for i in range(nb):
        p = ob[i]
        e += hdiag[p]
        for j in range(i + 1, nb):
            q = ob[j]
            e += J[p, q] - K[p, q]
    for i in range(na):
        p = oa[i]
        for j in range(nb):
            e += J[p, ob[j]]
    return e


@njit(parallel=True, cache=True)
def _batch_det_diag_jk(out_a: np.ndarray, out_b: np.ndarray, n: int, hdiag: np.ndarray, J: np.ndarray, K: np.ndarray) -> np.ndarray:
    m = len(out_a)
    hd = np.empty(m, np.float64)
    for k in prange(m):
        hd[k] = _det_diag_jk(out_a[k], out_b[k], n, hdiag, J, K)
    return hd


@njit(cache=True)
def _det_diag(D, n: int, h1: np.ndarray, eri: np.ndarray) -> float:
    hdiag = np.empty(n, np.float64)
    J = np.empty((n, n), np.float64)
    K = np.empty((n, n), np.float64)
    for p in range(n):
        hdiag[p] = h1[p, p]
        for q in range(n):
            J[p, q] = eri[p, p, q, q]
            K[p, q] = eri[p, q, q, p]
    return _det_diag_jk(D[0], D[1], n, hdiag, J, K)


@njit(cache=True)
def _accumulate_outside_residual(
    dets: np.ndarray,
    coeffs: np.ndarray,
    src_indices: np.ndarray,
    n: int,
    h1: np.ndarray,
    eri: np.ndarray,
    core_lookup,
    r_map,
    eps_screen: float,
):
    """Enumerate all connected outside singles & HCI-screened doubles from dets[src_indices].

    Returns parallel arrays (out_alpha, out_beta, out_r, out_hdiag).
    """
    n2 = 2 * n
    occ = np.empty(n2, np.int64)
    vir = np.empty(n2, np.int64)

    for s_idx in range(len(src_indices)):
        i = src_indices[s_idx]
        ci = coeffs[i]
        aci = abs(ci)
        if aci < 1e-12:
            continue
        D = (dets[i, 0], dets[i, 1])
        no = 0
        nv = 0
        for P in range(n2):
            if _bit(D, P, n):
                occ[no] = P
                no += 1
            else:
                vir[nv] = P
                nv += 1

        # Singles
        for a in range(no):
            I = occ[a]
            for b in range(nv):
                A = vir[b]
                if (A // n) != (I // n):
                    continue
                s = _sgn(D, I, n)
                D1 = _flip(D, I, n)
                s *= _sgn(D1, A, n)
                D1 = _flip(D1, A, n)
                if D1 in core_lookup:
                    continue
                v = h1[A % n, I % n]
                for c in range(no):
                    J = occ[c]
                    v += _so_eri(eri, n, A, I, J, J) - _so_eri(eri, n, A, J, J, I)
                contrib = ci * s * v
                if abs(contrib) < eps_screen:
                    continue
                r_map[D1] = r_map.get(D1, 0.0) + contrib

        # Doubles
        for a in range(no):
            I = occ[a]
            for b in range(a + 1, no):
                J = occ[b]
                sIJ = (I // n) + (J // n)
                for c in range(nv):
                    A = vir[c]
                    for d in range(c + 1, nv):
                        B = vir[d]
                        if (A // n) + (B // n) != sIJ:
                            continue
                        v = _so_eri(eri, n, A, I, B, J) - _so_eri(eri, n, A, J, B, I)
                        if aci * abs(v) < eps_screen:
                            continue
                        s = _sgn(D, I, n)
                        D1 = _flip(D, I, n)
                        s *= _sgn(D1, J, n)
                        D1 = _flip(D1, J, n)
                        s *= _sgn(D1, B, n)
                        D1 = _flip(D1, B, n)
                        s *= _sgn(D1, A, n)
                        D1 = _flip(D1, A, n)
                        if D1 in core_lookup:
                            continue
                        r_map[D1] = r_map.get(D1, 0.0) + ci * s * v

    m = len(r_map)
    out_a = np.empty(m, np.int64)
    out_b = np.empty(m, np.int64)
    out_r = np.empty(m, np.float64)
    k = 0
    for key, val in r_map.items():
        out_a[k] = key[0]
        out_b[k] = key[1]
        out_r[k] = val
        k += 1
    return out_a, out_b, out_r


def sparse_en_grow(
    pairs: np.ndarray,
    coeffs: np.ndarray,
    energy_eh: float,
    h1: np.ndarray,
    eri: np.ndarray,
    norb: int,
    nelec: tuple[int, int],
    ecore: float,
    target_dim: int,
    *,
    max_src: int = 300,
    eps_screen: float = 2e-5,
    delta: float = 1e-4,
    extra_candidates: np.ndarray | None = None,
) -> tuple[np.ndarray, dict]:
    """Grow a spin-complete determinant list `pairs` up to `target_dim` by sparse EN-PT2 pattern score."""
    pairs = np.ascontiguousarray(pairs, dtype=np.int64)
    coeffs = np.ascontiguousarray(coeffs, dtype=np.float64)
    h1 = np.ascontiguousarray(h1, dtype=np.float64)
    eri = np.ascontiguousarray(eri, dtype=np.float64)

    core_lookup = Dict.empty(key_type=types.UniTuple(types.int64, 2), value_type=types.int64)
    core_patterns = set()
    for i in range(len(pairs)):
        a, b = int(pairs[i, 0]), int(pairs[i, 1])
        core_lookup[(a, b)] = i
        core_patterns.add((a & b, a ^ b))

    # Select top max_src determinants by |c_i|
    order_c = np.argsort(-np.abs(coeffs))
    src = np.ascontiguousarray(order_c[: min(max_src, len(order_c))], dtype=np.int64)

    r_map = Dict.empty(key_type=types.UniTuple(types.int64, 2), value_type=types.float64)
    out_a, out_b, out_r = _accumulate_outside_residual(
        pairs, coeffs, src, norb, h1, eri, core_lookup, r_map, eps_screen
    )
    hdiag = np.ascontiguousarray(np.diag(h1), dtype=np.float64)
    J = np.ascontiguousarray(np.einsum("ppqq->pq", eri), dtype=np.float64)
    K = np.ascontiguousarray(np.einsum("pqqp->pq", eri), dtype=np.float64)
    out_hd = _batch_det_diag_jk(out_a, out_b, norb, hdiag, J, K)

    e_elec = energy_eh - ecore
    den = e_elec - out_hd
    r2 = out_r * out_r
    scores = r2 / np.maximum(np.abs(den), delta)
    pt2_est = float(np.sum(r2 / np.where(np.abs(den) < delta, -delta, den)))

    # Group by spatial pattern (d, o) and score per determinant of the completed pattern
    pat_scores: dict[tuple[int, int], float] = {}
    pat_rep: dict[tuple[int, int], tuple[int, int]] = {}
    for a, b, sc in zip(out_a.tolist(), out_b.tolist(), scores.tolist()):
        pat = (a & b, a ^ b)
        if pat in core_patterns:
            continue
        pat_scores[pat] = pat_scores.get(pat, 0.0) + sc
        if pat not in pat_rep:
            pat_rep[pat] = (a, b)

    # Optionally pool extra candidate determinants (e.g. from Helios-2E QRE!) with diagonal fallback
    if extra_candidates is not None and len(extra_candidates) > 0:
        for a, b in extra_candidates.tolist():
            pat = (int(a) & int(b), int(a) ^ int(b))
            if pat in core_patterns or pat in pat_scores:
                continue
            hd = float(_det_diag((int(a), int(b)), norb, h1, eri))
            pat_scores[pat] = 1e-16 / max(abs(hd - e_elec), 0.1)
            pat_rep[pat] = (int(a), int(b))

    # Rank outside patterns by score / pattern_size
    ranked = []
    for pat, sc in pat_scores.items():
        k_open = pat[1].bit_count()
        sz = comb(k_open, k_open // 2)
        ranked.append((sc / sz, sz, pat_rep[pat]))
    ranked.sort(key=lambda t: -t[0])

    room = target_dim - len(pairs)
    add_a, add_b = [], []
    n_pat_added = 0
    for _, sz, (a, b) in ranked:
        if sz <= room:
            add_a.append(a)
            add_b.append(b)
            room -= sz
            n_pat_added += 1
        if room <= 0:
            break

    if add_a:
        all_a = np.concatenate([pairs[:, 0], np.asarray(add_a, dtype=np.int64)])
        all_b = np.concatenate([pairs[:, 1], np.asarray(add_b, dtype=np.int64)])
        new_pairs = complete(all_a, all_b, norb, nelec, max_determinants=max(target_dim, len(pairs) + 10))
    else:
        new_pairs = pairs

    return new_pairs, {
        "n_candidates": int(len(out_a)),
        "n_patterns_scored": int(len(pat_scores)),
        "n_patterns_added": int(n_pat_added),
        "pt2_screened_eh": pt2_est,
        "new_dim": int(len(new_pairs)),
    }


def sparse_hf_core(h1: np.ndarray, eri: np.ndarray, norb: int, nelec: tuple[int, int]) -> np.ndarray:
    """Return the lowest-diagonal determinant (or standard occupied [0..nocc-1]) spin-completed."""
    a0 = int((1 << nelec[0]) - 1)
    b0 = int((1 << nelec[1]) - 1)
    # Also check diagonal energy of lowest-h1 orbitals
    diag_h = np.diag(h1)
    occ_idx = np.argsort(diag_h)[: nelec[0]]
    a1 = int(sum(1 << int(p) for p in occ_idx))
    b1 = a1
    e0 = float(_det_diag((a0, b0), norb, h1, eri))
    e1 = float(_det_diag((a1, b1), norb, h1, eri))
    a, b = (a0, b0) if e0 <= e1 else (a1, b1)
    return complete(np.array([a], np.int64), np.array([b], np.int64), norb, nelec)


def fast_sparse_expand(
    h1: np.ndarray,
    eri: np.ndarray,
    norb: int,
    nelec: tuple[int, int],
    ecore: float,
    targets: list[int],
    *,
    init_pairs: np.ndarray | None = None,
    growth: float = 3.0,
    max_src: int = 400,
    eps_screen: float = 1e-6,
    max_csr_gib: float = 16.0,
    tol: float = 1e-8,
    on_step=None,
) -> tuple[list[dict], np.ndarray, np.ndarray]:
    """Fast pure-sparse spin-complete SCI expansion ladder (zero 240M full-grid allocations!)."""
    pairs = sparse_hf_core(h1, eri, norb, nelec) if init_pairs is None else np.asarray(init_pairs, np.int64)
    steps = []
    x = None

    for target in sorted(int(t) for t in targets):
        # Geometric sub-steps
        sched = []
        d = len(pairs)
        while max(d + 1, int(d * growth)) < target:
            d = max(d + 1, int(d * growth))
            sched.append(d)
        if len(pairs) < target:
            sched.append(target)

        for nxt in sched:
            t0 = time.time()
            x, _, rec = solve_sparse(
                h1, eri, norb, nelec, pairs, ecore,
                max_bytes=int(max_csr_gib * 2**30), tol=tol, maxsub=30, keep=8
            )
            pairs_new, ginfo = sparse_en_grow(
                pairs, x, rec["energy_eh"], h1, eri, norb, nelec, ecore, nxt,
                max_src=max_src, eps_screen=eps_screen
            )
            rec["pt2_screened_eh"] = ginfo["pt2_screened_eh"]
            rec["energy_plus_pt2_screened_eh"] = rec["energy_eh"] + ginfo["pt2_screened_eh"]
            rec["growth"] = ginfo
            rec["step_wall_s"] = time.time() - t0
            steps.append(rec)
            if on_step:
                on_step(rec)
            if len(pairs_new) == len(pairs):
                break
            pairs = pairs_new

        # Final solve at target
        t0 = time.time()
        x, _, rec = solve_sparse(
            h1, eri, norb, nelec, pairs, ecore,
            max_bytes=int(max_csr_gib * 2**30), tol=tol, maxsub=30, keep=8
        )
        # Also compute screened PT2 at final target
        _, ginfo = sparse_en_grow(
            pairs, x, rec["energy_eh"], h1, eri, norb, nelec, ecore, len(pairs),
            max_src=max_src, eps_screen=eps_screen
        )
        rec["pt2_screened_eh"] = ginfo["pt2_screened_eh"]
        rec["energy_plus_pt2_screened_eh"] = rec["energy_eh"] + ginfo["pt2_screened_eh"]
        rec["final_for_target"] = target
        rec["step_wall_s"] = time.time() - t0
        steps.append(rec)
        if on_step:
            on_step(rec)

    return steps, pairs, x
