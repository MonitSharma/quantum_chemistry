"""Explicit sparse P H P and P S^2 P on a determinant list (fast backend for sparse selected spaces).

Configuration-complete spaces are very sparse inside their string grids (0.3-0.5% fill for the
2Fe-2S sampling controls), so product-grid kernels waste almost all their work. Here every
determinant enumerates its single and double excitations, looks each one up in a full-grid position
table and stores the matrix element, giving CSR matrices whose cost scales with the selected
dimension.

Conventions. A determinant is a 2*norb-bit spin-orbital string, alpha orbitals at bits 0..norb-1 and
beta at norb..2*norb-1, with creators in ascending spin-orbital order. This is PySCF's
``ci[ia, ib]`` convention (alpha creators left of beta). Signs come from applying the operators
one at a time. Matrix elements are spin-orbital Slater-Condon rules with chemist integrals
``eri[p,q,r,s] = (pq|rs)``. ``tests/test_phase0_spinsafe.py`` checks both matrices against PySCF.
"""
from __future__ import annotations

import numpy as np

try:
    import numba as nb
    njit = nb.njit
    prange = nb.prange
except ImportError:  # pragma: no cover
    raise ImportError("chemistry.spinsafe.detlist needs numba")


@njit(cache=True)
def _pc(x):
    c = 0
    while x:
        x &= x - 1
        c += 1
    return c


@njit(cache=True)
def _sgn(s, k):
    return 1.0 - 2.0 * (_pc(s & ((np.int64(1) << k) - 1)) & 1)


@njit(cache=True)
def _so_eri(eri, n, P, Q, R, S):
    if (P // n) != (Q // n) or (R // n) != (S // n):
        return 0.0
    return eri[P % n, Q % n, R % n, S % n]


@njit(cache=True)
def _lookup(D, n, addrA, addrB, nB, pos):
    mask = (np.int64(1) << n) - 1
    ia = addrA[D & mask]
    ib = addrB[D >> n]
    if ia < 0 or ib < 0:
        return -1
    return pos[np.int64(ia) * nB + ib]


@njit(cache=True)
def _row(D, n, h1, eri, addrA, addrB, nB, pos, cols, vals, fill):
    """Enumerate <D'|H|D> for the row of D; write when ``fill`` else only count. Returns count."""
    n2 = 2 * n
    occ = np.empty(n2, np.int64)
    vir = np.empty(n2, np.int64)
    no = 0
    nv = 0
    for P in range(n2):
        if (D >> P) & 1:
            occ[no] = P
            no += 1
        else:
            vir[nv] = P
            nv += 1
    k = 0
    # diagonal
    j0 = _lookup(D, n, addrA, addrB, nB, pos)
    e = 0.0
    for a in range(no):
        I = occ[a]
        e += h1[I % n, I % n]
        for b in range(no):
            J = occ[b]
            e += 0.5 * (_so_eri(eri, n, I, I, J, J) - _so_eri(eri, n, I, J, J, I))
    if fill:
        cols[k] = j0
        vals[k] = e
    k += 1
    # singles a_A^+ a_I, same spin
    for a in range(no):
        I = occ[a]
        for b in range(nv):
            A = vir[b]
            if (A // n) != (I // n):
                continue
            s = _sgn(D, I)
            D1 = D ^ (np.int64(1) << I)
            s *= _sgn(D1, A)
            D1 |= np.int64(1) << A
            j = _lookup(D1, n, addrA, addrB, nB, pos)
            if j < 0:
                continue
            if fill:
                v = h1[A % n, I % n]
                for c in range(no):
                    J = occ[c]
                    v += _so_eri(eri, n, A, I, J, J) - _so_eri(eri, n, A, J, J, I)
                cols[k] = j
                vals[k] = s * v
            k += 1
    # doubles a_A^+ a_B^+ a_J a_I, I<J occupied, A<B virtual, Ms conserved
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
                    s = _sgn(D, I)
                    D1 = D ^ (np.int64(1) << I)
                    s *= _sgn(D1, J)
                    D1 ^= np.int64(1) << J
                    s *= _sgn(D1, B)
                    D1 |= np.int64(1) << B
                    s *= _sgn(D1, A)
                    D1 |= np.int64(1) << A
                    j = _lookup(D1, n, addrA, addrB, nB, pos)
                    if j < 0:
                        continue
                    v = _so_eri(eri, n, A, I, B, J) - _so_eri(eri, n, A, J, B, I)
                    if v == 0.0:
                        continue
                    if fill:
                        cols[k] = j
                        vals[k] = s * v
                    k += 1
    return k


@njit(cache=True)
def _s2_row(D, n, addrA, addrB, nB, pos, cols, vals, fill):
    """Rows of S^2 = S_- S_+ (Ms = 0): diagonal n_beta_only; flips p(beta only)->alpha, q(alpha only)->beta."""
    mask = (np.int64(1) << n) - 1
    a = D & mask
    b = D >> n
    bo = b & ~a
    ao = a & ~b
    k = 0
    if fill:
        cols[k] = _lookup(D, n, addrA, addrB, nB, pos)
        vals[k] = float(_pc(bo))
    k += 1
    for p in range(n):
        if not (bo >> p) & 1:
            continue
        for q in range(n):
            if q == p or not (ao >> q) & 1:
                continue
            # a_{q beta}^+ a_{q alpha} a_{p alpha}^+ a_{p beta}, applied right to left
            s = _sgn(D, n + p)
            D1 = D ^ (np.int64(1) << (n + p))
            s *= _sgn(D1, p)
            D1 |= np.int64(1) << p
            s *= _sgn(D1, q)
            D1 ^= np.int64(1) << q
            s *= _sgn(D1, n + q)
            D1 |= np.int64(1) << (n + q)
            j = _lookup(D1, n, addrA, addrB, nB, pos)
            if j < 0:
                continue
            if fill:
                cols[k] = j
                vals[k] = s
            k += 1
    return k


@njit(parallel=True, cache=True)
def _count(dets, n, h1, eri, addrA, addrB, nB, pos, which):
    m = dets.size
    cnt = np.zeros(m, np.int64)
    dc = np.empty(1, np.int64)
    dv = np.empty(1, np.float64)
    for i in prange(m):
        if which == 0:
            cnt[i] = _row(dets[i], n, h1, eri, addrA, addrB, nB, pos, dc, dv, False)
        else:
            cnt[i] = _s2_row(dets[i], n, addrA, addrB, nB, pos, dc, dv, False)
    return cnt


@njit(parallel=True, cache=True)
def _fill(dets, n, h1, eri, addrA, addrB, nB, pos, indptr, indices, data, which):
    for i in prange(dets.size):
        a, b = indptr[i], indptr[i + 1]
        if which == 0:
            _row(dets[i], n, h1, eri, addrA, addrB, nB, pos, indices[a:b], data[a:b], True)
        else:
            _s2_row(dets[i], n, addrA, addrB, nB, pos, indices[a:b], data[a:b], True)


@njit(parallel=True, cache=True)
def csr_matvec(indptr, indices, data, x):
    y = np.empty(indptr.size - 1)
    for i in prange(indptr.size - 1):
        acc = 0.0
        for k in range(indptr[i], indptr[i + 1]):
            acc += data[k] * x[indices[k]]
        y[i] = acc
    return y


class CSR:
    def __init__(self, indptr, indices, data):
        self.indptr, self.indices, self.data = indptr, indices, data

    @property
    def nnz(self):
        return int(self.data.size)

    def matvec(self, x):
        return csr_matvec(self.indptr, self.indices, self.data, np.ascontiguousarray(x))

    def diagonal(self):
        # the first entry of every row is its diagonal
        return self.data[self.indptr[:-1]].copy()


def determinants_from_mask(mask, A, B, n):
    if not 1 <= n <= 31:
        raise ValueError("packed determinant backend supports at most 31 spatial orbitals")
    idx = np.flatnonzero(mask.ravel())
    nB = mask.shape[1]
    return idx, A[idx // nB] | (B[idx % nB] << n)


def build(idx, dets, n, h1, eri, A, B, shape, which, max_bytes=None):
    """CSR of P H P (which=0) or P S^2 P (which=1). Raises MemoryError above ``max_bytes``."""
    addrA = -np.ones(1 << n, np.int32)
    addrA[A] = np.arange(A.size, dtype=np.int32)
    addrB = -np.ones(1 << n, np.int32)
    addrB[B] = np.arange(B.size, dtype=np.int32)
    pos = -np.ones(shape[0] * shape[1], np.int32 if idx.size < 2 ** 31 else np.int64)
    pos[idx] = np.arange(idx.size, dtype=pos.dtype)
    h1 = np.ascontiguousarray(h1, dtype=np.float64)
    eri = np.ascontiguousarray(eri, dtype=np.float64)
    cnt = _count(dets, n, h1, eri, addrA, addrB, shape[1], pos, which)
    indptr = np.zeros(dets.size + 1, np.int64)
    np.cumsum(cnt, out=indptr[1:])
    nnz = int(indptr[-1])
    if max_bytes is not None and nnz * 12 > max_bytes:
        raise MemoryError(f"CSR would need {nnz * 12 / 2 ** 30:.1f} GiB (nnz {nnz})")
    indices = np.empty(nnz, np.int32 if idx.size < 2 ** 31 else np.int64)
    data = np.empty(nnz)
    _fill(dets, n, h1, eri, addrA, addrB, shape[1], pos, indptr, indices, data, which)
    return CSR(indptr, indices, data)
