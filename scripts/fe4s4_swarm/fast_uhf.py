"""Numba-accelerated exact product-space selected-CI solver for spin-unrestricted (UHF) Hamiltonians.

Exact drop-in acceleration of `research/4fe4s/hybrid/bs_sqd_zenodo/scripts/uhf_small.py` and `fe_select.py`:
- Uses exact 2-fold pair symmetry (pq|rs) = (qp|rs) = (pq|sr) -> N_pair = n*(n+1)//2 (666 for n=36 vs 1296).
- Parallel Numba kernels for same-spin Slater-Condon construction, cross-spin sigma contraction,
  exact UHF <S^2> evaluation, and second-order perturbative (PT2) string selection.
- Memory footprint O(|A|*|B| + n_threads * N_pair * |B|), allowing K=2048..4096 (d = 4.2M..16.8M)
  comfortably inside a single SMU NUMA node (~117 GiB RAM).
"""
from __future__ import annotations

import itertools
import numpy as np
import numba as nb
from pyscf import lib


@nb.njit(inline="always")
def _popcount64(x: np.int64) -> np.int64:
    c = np.int64(0)
    u = np.uint64(x)
    while u != 0:
        u &= u - np.uint64(1)
        c += 1
    return c


@nb.njit(inline="always")
def _ctz64(x: np.int64) -> np.int64:
    u = np.uint64(x)
    c = np.int64(0)
    while (u & np.uint64(1)) == 0:
        u >>= np.uint64(1)
        c += 1
    return c


@nb.njit(inline="always")
def _sign_between(s: np.int64, p: np.int64, q: np.int64) -> float:
    lo = p if p < q else q
    hi = q if p < q else p
    mask = ((np.int64(1) << hi) - np.int64(1)) & ~((np.int64(1) << (lo + np.int64(1))) - np.int64(1))
    return -1.0 if (_popcount64(s & mask) & 1) else 1.0


@nb.njit(inline="always")
def _pair_idx(p: np.int64, q: np.int64) -> np.int64:
    hi = p if p >= q else q
    lo = q if p >= q else p
    return (hi * (hi + np.int64(1))) // np.int64(2) + lo


@nb.njit(parallel=True)
def _build_spin_block_numba(S: np.ndarray, h: np.ndarray, e: np.ndarray, n: int):
    """Build dense same-spin Hamiltonian H_S and CSR transition tables for one spin sector."""
    K = S.shape[0]
    Hs = np.zeros((K, K), dtype=np.float64)
    J = np.empty((n, n), dtype=np.float64)
    X = np.empty((n, n), dtype=np.float64)
    for i in range(n):
        for j in range(n):
            J[i, j] = e[i, i, j, j]
            X[i, j] = e[i, j, j, i]

    # Occupied orbital list per string
    ne_max = n
    occs = np.empty((K, ne_max), dtype=np.int64)
    nocc = np.empty(K, dtype=np.int64)
    for a in nb.prange(K):
        sa = S[a]
        cnt = np.int64(0)
        for p in range(n):
            if (sa >> p) & 1:
                occs[a, cnt] = p
                cnt += 1
        nocc[a] = cnt
        diag_val = 0.0
        for ii in range(cnt):
            p = occs[a, ii]
            diag_val += h[p, p]
            for jj in range(cnt):
                q = occs[a, jj]
                diag_val += 0.5 * (J[p, q] - X[p, q])
        Hs[a, a] = diag_val

    # First pass: count single transitions per row a (including diagonal nocc[a])
    row_cnt = np.empty(K, dtype=np.int64)
    for a in nb.prange(K):
        sa = S[a]
        c = nocc[a]
        for b in range(K):
            if a == b:
                continue
            if _popcount64(sa ^ S[b]) == 2:
                c += 1
        row_cnt[a] = c

    row_ptr = np.zeros(K + 1, dtype=np.int64)
    for a in range(K):
        row_ptr[a + 1] = row_ptr[a] + row_cnt[a]
    nnz = row_ptr[K]

    col_j = np.empty(nnz, dtype=np.int64)
    col_pq = np.empty(nnz, dtype=np.int64)       # full p*n + q (for <S^2> and PT2)
    col_pair = np.empty(nnz, dtype=np.int64)     # symmetric pair index in [0, n*(n+1)/2)
    col_sg = np.empty(nnz, dtype=np.float64)

    # Second pass: fill Hs (singles + doubles) and CSR single-transition tables
    for a in nb.prange(K):
        sa = S[a]
        na_occ = nocc[a]
        pos = row_ptr[a]
        # Diagonal number-operator transitions
        for ii in range(na_occ):
            p = occs[a, ii]
            col_j[pos] = a
            col_pq[pos] = p * n + p
            col_pair[pos] = _pair_idx(p, p)
            col_sg[pos] = 1.0
            pos += 1

        for b in range(K):
            if a == b:
                continue
            sb = S[b]
            diff = sa ^ sb
            d = _popcount64(diff)
            if d == 2:
                # Transition <a| E_{p, q} |b>: annihilate q in b, create p in b -> gives a
                # Wait: in uhf_small.py, TA has (I=a, J=b, pq=p*n+q, s=<a|E_pq|b>)
                p = _ctz64(sa & diff)   # occupied in a, empty in b
                q = _ctz64(sb & diff)   # occupied in b, empty in a
                sg = _sign_between(sb, p, q)
                col_j[pos] = b
                col_pq[pos] = p * n + q
                col_pair[pos] = _pair_idx(p, q)
                col_sg[pos] = sg
                pos += 1
                if b > a:
                    val = h[p, q]
                    for jj in range(na_occ):
                        k = occs[a, jj]
                        if k != p:
                            val += e[p, q, k, k] - e[p, k, k, q]
                    Hs[a, b] = sg * val
                    Hs[b, a] = sg * val
            elif d == 4 and b > a:
                rem = sa & diff
                i0 = _ctz64(rem)
                i1 = _ctz64(rem ^ (np.int64(1) << i0))
                add = sb & diff
                a0 = _ctz64(add)
                a1 = _ctz64(add ^ (np.int64(1) << a0))
                # Same sign convention as uhf_small.py: annihilate i0, i1; create a1, a0
                s1 = sa
                sg = 1.0
                if _popcount64(s1 & ((np.int64(1) << i0) - np.int64(1))) & 1:
                    sg = -sg
                s1 ^= np.int64(1) << i0
                if _popcount64(s1 & ((np.int64(1) << i1) - np.int64(1))) & 1:
                    sg = -sg
                s1 ^= np.int64(1) << i1
                if _popcount64(s1 & ((np.int64(1) << a1) - np.int64(1))) & 1:
                    sg = -sg
                s1 |= np.int64(1) << a1
                if _popcount64(s1 & ((np.int64(1) << a0) - np.int64(1))) & 1:
                    sg = -sg
                val = sg * (e[a0, i0, a1, i1] - e[a0, i1, a1, i0])
                Hs[a, b] = val
                Hs[b, a] = val

    return Hs, row_ptr, col_j, col_pq, col_pair, col_sg


@nb.njit(parallel=True)
def _cross_sigma_sym(
    C: np.ndarray,
    Vsym: np.ndarray,
    ptr_a: np.ndarray,
    ja_arr: np.ndarray,
    pair_a: np.ndarray,
    sg_a: np.ndarray,
    ptr_b: np.ndarray,
    jb_arr: np.ndarray,
    pair_b: np.ndarray,
    sg_b: np.ndarray,
) -> np.ndarray:
    """Exact cross-spin sigma contraction using symmetric orbital pairs (N_pair = n*(n+1)//2).

    out[ia, ib] = sum_{t in A(ia)} sum_{u in B(ib)} sg_a[t] sg_b[u] Vsym[pair_a[t], pair_b[u]] C[ja[t], jb[u]]
    """
    nA, nB = C.shape
    npair = Vsym.shape[0]
    out = np.zeros((nA, nB), dtype=np.float64)
    for ia in nb.prange(nA):
        p0 = ptr_a[ia]
        p1 = ptr_a[ia + 1]
        ma = p1 - p0
        if ma == 0:
            continue
        # Compact gather of (ma, nB) and V slice (npair, ma)
        tmp = np.empty((ma, nB), dtype=np.float64)
        Vsub = np.empty((npair, ma), dtype=np.float64)
        for t in range(ma):
            idx = p0 + t
            ja = ja_arr[idx]
            sa = sg_a[idx]
            pa = pair_a[idx]
            for jb in range(nB):
                tmp[t, jb] = sa * C[ja, jb]
            for r in range(npair):
                Vsub[r, t] = Vsym[pa, r]
        # Dense GEMM: W[rs_pair, jb] = sum_t Vsub[rs_pair, t] * tmp[t, jb]
        W = Vsub @ tmp
        for ib in range(nB):
            q0 = ptr_b[ib]
            q1 = ptr_b[ib + 1]
            acc = 0.0
            for u in range(q0, q1):
                acc += sg_b[u] * W[pair_b[u], jb_arr[u]]
            out[ia, ib] = acc
    return out


@nb.njit(parallel=True)
def _cross_sigma_full(
    C: np.ndarray,
    Vfull: np.ndarray,
    ptr_a: np.ndarray,
    ja_arr: np.ndarray,
    pq_a: np.ndarray,
    sg_a: np.ndarray,
    ptr_b: np.ndarray,
    jb_arr: np.ndarray,
    pq_b: np.ndarray,
    sg_b: np.ndarray,
) -> np.ndarray:
    """Exact cross-spin contraction for asymmetric operators (such as UHF <S^2>)."""
    nA, nB = C.shape
    n2 = Vfull.shape[0]
    out = np.zeros((nA, nB), dtype=np.float64)
    for ia in nb.prange(nA):
        p0 = ptr_a[ia]
        p1 = ptr_a[ia + 1]
        ma = p1 - p0
        if ma == 0:
            continue
        tmp = np.empty((ma, nB), dtype=np.float64)
        Vsub = np.empty((n2, ma), dtype=np.float64)
        for t in range(ma):
            idx = p0 + t
            ja = ja_arr[idx]
            sa = sg_a[idx]
            pqa = pq_a[idx]
            for jb in range(nB):
                tmp[t, jb] = sa * C[ja, jb]
            for r in range(n2):
                Vsub[r, t] = Vfull[pqa, r]
        W = Vsub @ tmp
        for ib in range(nB):
            q0 = ptr_b[ib]
            q1 = ptr_b[ib + 1]
            acc = 0.0
            for u in range(q0, q1):
                acc += sg_b[u] * W[pq_b[u], jb_arr[u]]
            out[ia, ib] = acc
    return out


def _pack_sym_v(eab: np.ndarray, n: int) -> np.ndarray:
    """Pack symmetric (pq|rs)_ab of shape (n,n,n,n) into (npair, npair) with pair(p,q) = hi*(hi+1)//2+lo."""
    npair = n * (n + 1) // 2
    p_idx = np.empty(npair, dtype=np.int64)
    q_idx = np.empty(npair, dtype=np.int64)
    k = 0
    for hi in range(n):
        for lo in range(hi + 1):
            p_idx[k] = hi
            q_idx[k] = lo
            k += 1
    Vsym = eab[p_idx[:, None], q_idx[:, None], p_idx[None, :], q_idx[None, :]]
    return np.ascontiguousarray(Vsym, dtype=np.float64)


class FastUHF:
    """Exact Numba-parallel UHF product-space selected-CI solver."""

    def __init__(self, ham):
        self.h = ham
        self.norb = int(ham.norb)
        self.Vsym = _pack_sym_v(ham.eab, self.norb)
        self.Vfull = np.ascontiguousarray(ham.eab.reshape(self.norb * self.norb, self.norb * self.norb))
        self.mode = "numba_sym"
        self.Msize = None
        self.sys = None

    def build(self, A, B):
        n = self.norb
        A_arr = np.asarray(sorted(set(int(x) for x in A)), dtype=np.int64)
        B_arr = np.asarray(sorted(set(int(x) for x in B)), dtype=np.int64)
        HA, ptr_a, ja, pqa, pair_a, sga = _build_spin_block_numba(A_arr, self.h.h1a, self.h.eaa, n)
        HB, ptr_b, jb, pqb, pair_b, sgb = _build_spin_block_numba(B_arr, self.h.h1b, self.h.ebb, n)
        self.Msize = (int(ptr_a[-1]), int(ptr_b[-1]))
        OA = ((A_arr[:, None] >> np.arange(n, dtype=np.int64)[None, :]) & 1).astype(np.float64)
        OB = ((B_arr[:, None] >> np.arange(n, dtype=np.int64)[None, :]) & 1).astype(np.float64)
        Vd = np.einsum("ppqq->pq", self.h.eab)
        hd = np.diag(HA)[:, None] + np.diag(HB)[None, :] + OA @ Vd @ OB.T
        self.sys = dict(
            A=A_arr, B=B_arr, HA=HA, HB=HB, hd=hd,
            ptr_a=ptr_a, ja=ja, pqa=pqa, pair_a=pair_a, sga=sga,
            ptr_b=ptr_b, jb=jb, pqb=pqb, pair_b=pair_b, sgb=sgb,
        )
        return self.sys

    def matvec(self, c: np.ndarray) -> np.ndarray:
        s = self.sys
        nA, nB = len(s["A"]), len(s["B"])
        C = np.ascontiguousarray(c.reshape(nA, nB), dtype=np.float64)
        out = s["HA"] @ C + C @ s["HB"].T
        out += _cross_sigma_sym(
            C, self.Vsym,
            s["ptr_a"], s["ja"], s["pair_a"], s["sga"],
            s["ptr_b"], s["jb"], s["pair_b"], s["sgb"],
        )
        return out.ravel()

    def energy_and_residual(self, c: np.ndarray) -> tuple[float, float, float]:
        """Independent Rayleigh quotient <c|H|c>/<c|c> and projected residual ||Hc - Ec||."""
        v = np.asarray(c, dtype=np.float64).ravel()
        nrm2 = float(np.dot(v, v))
        v_unit = v / np.sqrt(nrm2)
        hv = self.matvec(v_unit)
        e_elec = float(np.dot(v_unit, hv))
        res = float(np.linalg.norm(hv - e_elec * v_unit))
        return e_elec + float(self.h.ecore), res, float(np.sqrt(nrm2))

    def compute_s2(self, c: np.ndarray, mo_a: np.ndarray, mo_b: np.ndarray) -> float:
        """Exact <Psi|S^2|Psi> in the UHF basis with orthogonal orbital matrices (mo_a, mo_b).

        Uses S_ab = mo_a.T @ mo_b, and:
            S^2 = S_z(S_z + 1) + N_beta - sum_{p,q,r,s} S_{pq} S_{rs} E^a_{rp} E^b_{qs}.
        """
        s = self.sys
        n = self.norb
        nA, nB = len(s["A"]), len(s["B"])
        C = np.ascontiguousarray(c.reshape(nA, nB), dtype=np.float64)
        C = C / np.linalg.norm(C)
        Sab = np.asarray(mo_a, dtype=np.float64).T @ np.asarray(mo_b, dtype=np.float64)
        # Vfull[rp, qs] = S[p, q] * S[r, s] (alpha index first, beta index second)
        V_s2 = np.ascontiguousarray(
            np.einsum("pq,rs->rpqs", Sab, Sab).reshape(n * n, n * n),
            dtype=np.float64,
        )
        sc = _cross_sigma_full(
            C, V_s2,
            s["ptr_a"], s["ja"], s["pqa"], s["sga"],
            s["ptr_b"], s["jb"], s["pqb"], s["sgb"],
        )
        nea, neb = self.h.nelec
        sz = 0.5 * (nea - neb)
        return float(sz * (sz + 1.0) + neb - np.vdot(C, sc))

    def solve(self, A, B, tol_resid=5e-8, max_cycle=400, max_space=24, keep=4, ci0=None, tol=None):
        """Thick-restart Davidson stopping strictly on physical residual ||Hc - Ec|| < tol_resid."""
        if tol is not None and tol_resid == 5e-8:
            # Backward-compatible mapping if caller passes tol
            tol_resid = min(5e-8, max(1e-12, float(tol)))
        s = self.build(A, B)
        hd = s["hd"].ravel()
        dim = hd.shape[0]
        if dim == 1:
            e = float(hd[0])
            return float(e + self.h.ecore), np.ones((1, 1), dtype=np.float64), (s["A"], s["B"]), 0.0
        if ci0 is None:
            x = np.zeros(dim, dtype=np.float64)
            x[int(np.argmin(hd))] = 1.0
        else:
            x = np.asarray(ci0, dtype=np.float64).ravel().copy()
            x /= np.linalg.norm(x)

        X = [x]
        HX = [self.matvec(x)]
        A_mat = np.array([[float(np.dot(x, HX[0]))]], dtype=np.float64)
        e = A_mat[0, 0]
        c = x
        rn = float("inf")

        for _ in range(max_cycle):
            w, v = np.linalg.eigh(0.5 * (A_mat + A_mat.T))
            e = float(w[0])
            c = np.zeros(dim, dtype=np.float64)
            hc = np.zeros(dim, dtype=np.float64)
            for i in range(len(X)):
                vi = v[i, 0]
                c += vi * X[i]
                hc += vi * HX[i]
            r = hc - e * c
            rn = float(np.linalg.norm(r))
            if rn < tol_resid or len(X) >= dim:
                break
            denom = hd - e
            denom = np.where(np.abs(denom) < 1e-4, np.where(denom >= 0, 1e-4, -1e-4), denom)
            t = -r / denom
            if len(X) >= max_space:
                k = min(keep, len(X))
                new_X = [c]
                new_HX = [hc]
                for j in range(1, k):
                    xj = np.zeros(dim, dtype=np.float64)
                    hxj = np.zeros(dim, dtype=np.float64)
                    for i in range(len(X)):
                        vij = v[i, j]
                        xj += vij * X[i]
                        hxj += vij * HX[i]
                    new_X.append(xj)
                    new_HX.append(hxj)
                X, HX = new_X, new_HX
                A_mat = np.diag(w[:k]).astype(np.float64)
            for _ in range(2):
                for xx in X:
                    t -= float(np.dot(xx, t)) * xx
            tn = float(np.linalg.norm(t))
            if tn < 1e-14:
                break
            t /= tn
            ht = self.matvec(t)
            m = len(X)
            row = np.array([float(np.dot(xx, ht)) for xx in X], dtype=np.float64)
            An = np.empty((m + 1, m + 1), dtype=np.float64)
            An[:m, :m] = A_mat
            An[:m, m] = row
            An[m, :m] = row
            An[m, m] = float(np.dot(t, ht))
            A_mat = An
            X.append(t)
            HX.append(ht)

        c /= np.linalg.norm(c)
        hv = self.matvec(c)
        e = float(np.dot(c, hv))
        rn = float(np.linalg.norm(hv - e * c))
        return float(e + self.h.ecore), c.reshape(len(s["A"]), len(s["B"])), (s["A"], s["B"]), rn


@nb.njit(parallel=True)
def _pt2_score_numba(
    cand: np.ndarray,
    S: np.ndarray,
    h: np.ndarray,
    e: np.ndarray,
    P_top: np.ndarray,      # (|S|, ntop)
    Z_top: np.ndarray,      # (ntop, |S|, npair): Z_top[col, j, pair_a] = sum_{b''} (V @ E^b)_{pair_a} P[j, b'']
    e_other_diag: np.ndarray,  # (ntop,)
    Ob_top: np.ndarray,     # (ntop, n)
    Vd: np.ndarray,         # (n, n)
    e0_elec: float,
    n: int,
) -> np.ndarray:
    """Parallel exact second-order perturbative string scoring for candidate strings `cand`."""
    nc = cand.shape[0]
    nS = S.shape[0]
    ntop = P_top.shape[1]
    scores = np.zeros(nc, dtype=np.float64)

    J = np.empty((n, n), dtype=np.float64)
    X = np.empty((n, n), dtype=np.float64)
    for p in range(n):
        for q in range(n):
            J[p, q] = e[p, p, q, q]
            X[p, q] = e[p, q, q, p]

    # Precompute occupied lists for S
    occs_S = np.empty((nS, n), dtype=np.int64)
    nocc_S = np.empty(nS, dtype=np.int64)
    for j in range(nS):
        sj = S[j]
        cnt = np.int64(0)
        for p in range(n):
            if (sj >> p) & 1:
                occs_S[j, cnt] = p
                cnt += 1
        nocc_S[j] = cnt

    for i in nb.prange(nc):
        sc = cand[i]
        # Diagonal energy of sc
        occ_c = np.empty(n, dtype=np.int64)
        nc_occ = np.int64(0)
        for p in range(n):
            if (sc >> p) & 1:
                occ_c[nc_occ] = p
                nc_occ += 1
        dc = 0.0
        for ii in range(nc_occ):
            p = occ_c[ii]
            dc += h[p, p]
            for jj in range(nc_occ):
                q = occ_c[jj]
                dc += 0.5 * (J[p, q] - X[p, q])

        sig = np.zeros(ntop, dtype=np.float64)
        for j in range(nS):
            sj = S[j]
            diff = sc ^ sj
            d = _popcount64(diff)
            if d == 2:
                # sc = E_{x, ii} |sj>
                ii_orb = _ctz64(sj & diff)
                x_orb = _ctz64(sc & diff)
                sg = _sign_between(sj, x_orb, ii_orb)
                val = h[x_orb, ii_orb]
                nj = nocc_S[j]
                for kk in range(nj):
                    k = occs_S[j, kk]
                    if k != ii_orb:
                        val += e[x_orb, ii_orb, k, k] - e[x_orb, k, k, ii_orb]
                h_ij = sg * val
                pidx = _pair_idx(x_orb, ii_orb)
                for col in range(ntop):
                    sig[col] += h_ij * P_top[j, col] + sg * Z_top[col, j, pidx]
            elif d == 4:
                rem = sj & diff
                i0 = _ctz64(rem)
                i1 = _ctz64(rem ^ (np.int64(1) << i0))
                add = sc & diff
                p0 = _ctz64(add)
                p1 = _ctz64(add ^ (np.int64(1) << p0))
                s1 = sj
                sg = 1.0
                if _popcount64(s1 & ((np.int64(1) << i0) - np.int64(1))) & 1:
                    sg = -sg
                s1 ^= np.int64(1) << i0
                if _popcount64(s1 & ((np.int64(1) << i1) - np.int64(1))) & 1:
                    sg = -sg
                s1 ^= np.int64(1) << i1
                if _popcount64(s1 & ((np.int64(1) << p1) - np.int64(1))) & 1:
                    sg = -sg
                s1 |= np.int64(1) << p1
                if _popcount64(s1 & ((np.int64(1) << p0) - np.int64(1))) & 1:
                    sg = -sg
                h_ij = sg * (e[p0, i0, p1, i1] - e[p0, i1, p1, i0])
                for col in range(ntop):
                    sig[col] += h_ij * P_top[j, col]

        tot = 0.0
        for col in range(ntop):
            # Cross diagonal: sum_{p in occ_c, q in occ_b} Vd[p, q]
            v_cross = 0.0
            for ii in range(nc_occ):
                p = occ_c[ii]
                for q in range(n):
                    if Ob_top[col, q] > 0.5:
                        v_cross += Vd[p, q]
            hdd = dc + e_other_diag[col] + v_cross
            tot -= (sig[col] * sig[col]) / (e0_elec - hdd)
        scores[i] = tot

    return scores


def singles_doubles(s: int, n: int) -> np.ndarray:
    occ = [i for i in range(n) if (s >> i) & 1]
    vir = [i for i in range(n) if not ((s >> i) & 1)]
    out = [s ^ (1 << i) ^ (1 << a) for i in occ for a in vir]
    out += [
        s ^ (1 << i) ^ (1 << j) ^ (1 << a) ^ (1 << b)
        for i, j in itertools.combinations(occ, 2)
        for a, b in itertools.combinations(vir, 2)
    ]
    return np.asarray(out, dtype=np.int64)


def fast_pt2_select(solver: FastUHF, psi: np.ndarray, e0: float, spin: str, cand, add: int, nother: int = 32):
    """Exact Numba-parallel replacement for `fe_select.pt2_select`."""
    hm = solver.h
    s = solver.sys
    n = hm.norb
    npair = n * (n + 1) // 2
    if spin == "a":
        S_own, S_other = s["A"], s["B"]
        h_own, e_own = hm.h1a, hm.eaa
        Vsym = solver.Vsym          # [pair_a, pair_b]
        P = psi                     # (|A|, |B|)
        H_other_diag = np.diag(s["HB"])
        ptr_o, jo, pair_o, sgo = s["ptr_b"], s["jb"], s["pair_b"], s["sgb"]
        Vd = np.ascontiguousarray(np.einsum("ppqq->pq", hm.eab))
    else:
        S_own, S_other = s["B"], s["A"]
        h_own, e_own = hm.h1b, hm.ebb
        Vsym = np.ascontiguousarray(solver.Vsym.T)  # [pair_b, pair_a]
        P = np.ascontiguousarray(psi.T)             # (|B|, |A|)
        H_other_diag = np.diag(s["HA"])
        ptr_o, jo, pair_o, sgo = s["ptr_a"], s["ja"], s["pair_a"], s["sga"]
        Vd = np.ascontiguousarray(np.einsum("ppqq->qp", hm.eab))

    cand_arr = np.setdiff1d(np.asarray(cand, dtype=np.int64), S_own)
    if len(cand_arr) == 0:
        return np.empty(0, dtype=np.int64), 0.0
    w_other = (P ** 2).sum(axis=0)
    top = np.sort(np.argsort(-w_other)[: min(nother, len(S_other))])
    ntop = len(top)
    P_top = np.ascontiguousarray(P[:, top], dtype=np.float64)

    # Precompute Z_top[col, j, pair_own] = sum_{u in O(b)} sgo[u] * P[j, jo[u]] * Vsym[pair_own, pair_o[u]]
    Z_top = np.zeros((ntop, len(S_own), npair), dtype=np.float64)
    for col, b in enumerate(top):
        q0, q1 = int(ptr_o[b]), int(ptr_o[b + 1])
        if q0 == q1:
            continue
        # Gather weighted P columns for transitions into b, accumulate by pair_o
        # Direct: (|S_own|, m) @ (m, npair)
        m = q1 - q0
        X_b = P[:, jo[q0:q1]] * sgo[q0:q1][None, :]   # (|S_own|, m)
        V_b = Vsym[:, pair_o[q0:q1]].T                # (m, npair)
        Z_top[col] = X_b @ V_b

    Ob_top = np.ascontiguousarray(
        ((S_other[top][:, None] >> np.arange(n, dtype=np.int64)[None, :]) & 1).astype(np.float64)
    )
    e_other_diag = np.ascontiguousarray(H_other_diag[top], dtype=np.float64)

    scores = _pt2_score_numba(
        cand_arr, S_own, np.ascontiguousarray(h_own), np.ascontiguousarray(e_own),
        P_top, Z_top, e_other_diag, Ob_top, Vd, float(e0 - hm.ecore), n,
    )
    order = np.argsort(-scores)[:add]
    return cand_arr[order], float(-scores.sum())
