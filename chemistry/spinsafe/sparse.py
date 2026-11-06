"""Sparse paired-word Hamiltonian backend: no full-grid masks or address arrays.

Supports up to 63 spatial orbitals (126 spin orbitals). The selected-space CSR
still scales with the actual retained couplings; memory caps are checked before fill.
"""
import time
from itertools import combinations
from math import comb
import numpy as np
from numba import njit, prange, types
from numba.typed import Dict
from .detlist import _pc, _so_eri, CSR
from .solver import MaskedHamiltonian, davidson
from chemistry.teacher.sparse import validate_occupations


@njit(cache=True)
def _bit(D, k, n):
    return (D[0] >> k) & 1 if k < n else (D[1] >> (k - n)) & 1


@njit(cache=True)
def _flip(D, k, n):
    return (D[0] ^ (np.int64(1) << k), D[1]) if k < n else (D[0], D[1] ^ (np.int64(1) << (k - n)))


@njit(cache=True)
def _sgn(D, k, n):
    count = _pc(D[0] & ((np.int64(1) << k) - 1)) if k < n else _pc(D[0]) + _pc(D[1] & ((np.int64(1) << (k - n)) - 1))
    return 1.0 - 2.0 * (count & 1)


@njit(cache=True)
def _lookup(D, n, lookup):
    return lookup.get(D, -1)


@njit(cache=True)
def _row(D, n, h1, eri, lookup, cols, vals, fill):
    """Enumerate <D'|H|D> for the row of D; write when ``fill`` else only count. Returns count."""
    n2 = 2 * n
    occ = np.empty(n2, np.int64)
    vir = np.empty(n2, np.int64)
    no = 0
    nv = 0
    for P in range(n2):
        if _bit(D, P, n):
            occ[no] = P
            no += 1
        else:
            vir[nv] = P
            nv += 1
    k = 0
    # diagonal
    j0 = _lookup(D, n, lookup)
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
            s = _sgn(D, I, n)
            D1 = _flip(D, I, n)
            s *= _sgn(D1, A, n)
            D1 = _flip(D1, A, n)
            j = _lookup(D1, n, lookup)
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
                    s = _sgn(D, I, n)
                    D1 = _flip(D, I, n)
                    s *= _sgn(D1, J, n)
                    D1 = _flip(D1, J, n)
                    s *= _sgn(D1, B, n)
                    D1 = _flip(D1, B, n)
                    s *= _sgn(D1, A, n)
                    D1 = _flip(D1, A, n)
                    j = _lookup(D1, n, lookup)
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
def _s2_row(D, n, lookup, cols, vals, fill):
    """Rows of S^2 = S_- S_+ (Ms = 0): diagonal n_beta_only; flips p(beta only)->alpha, q(alpha only)->beta."""
    a, b = D
    bo = b & ~a
    ao = a & ~b
    k = 0
    if fill:
        cols[k] = _lookup(D, n, lookup)
        vals[k] = float(_pc(bo))
    k += 1
    for p in range(n):
        if not (bo >> p) & 1:
            continue
        for q in range(n):
            if q == p or not (ao >> q) & 1:
                continue
            # a_{q beta}^+ a_{q alpha} a_{p alpha}^+ a_{p beta}, applied right to left
            s = _sgn(D, n + p, n)
            D1 = _flip(D, n + p, n)
            s *= _sgn(D1, p, n)
            D1 = _flip(D1, p, n)
            s *= _sgn(D1, q, n)
            D1 = _flip(D1, q, n)
            s *= _sgn(D1, n + q, n)
            D1 = _flip(D1, (n + q), n)
            j = _lookup(D1, n, lookup)
            if j < 0:
                continue
            if fill:
                cols[k] = j
                vals[k] = s
            k += 1
    return k


@njit(parallel=True, cache=True)
def _count(dets, n, h1, eri, lookup, which):
    m = dets.shape[0]
    cnt = np.zeros(m, np.int64)
    dc = np.empty(1, np.int64)
    dv = np.empty(1, np.float64)
    for i in prange(m):
        if which == 0:
            cnt[i] = _row((dets[i, 0], dets[i, 1]), n, h1, eri, lookup, dc, dv, False)
        else:
            cnt[i] = _s2_row((dets[i, 0], dets[i, 1]), n, lookup, dc, dv, False)
    return cnt


@njit(parallel=True, cache=True)
def _fill(dets, n, h1, eri, lookup, indptr, indices, data, which):
    for i in prange(dets.shape[0]):
        a, b = indptr[i], indptr[i + 1]
        if which == 0:
            _row((dets[i, 0], dets[i, 1]), n, h1, eri, lookup, indices[a:b], data[a:b], True)
        else:
            _s2_row((dets[i, 0], dets[i, 1]), n, lookup, indices[a:b], data[a:b], True)




def complete(alpha, beta, norb, nelec, max_determinants=1_000_000):
    """Complete spatial patterns without packing them together; global Ms=0 only."""
    alpha, beta = np.asarray(alpha, dtype=np.int64), np.asarray(beta, dtype=np.int64)
    validate_occupations(alpha, beta, norb, nelec)
    if nelec[0] != nelec[1]:
        raise ValueError("global spin completion currently requires Ms=0")
    patterns = sorted({(int(a & b), int(a ^ b)) for a, b in zip(alpha, beta)})
    dimension = sum(comb(o.bit_count(), o.bit_count() // 2) for _, o in patterns)
    if dimension > max_determinants:
        raise MemoryError(f"spin completion needs {dimension} determinants; cap {max_determinants}")
    pairs = []
    for d, o in patterns:
        opens = [i for i in range(norb) if (o >> i) & 1]
        for chosen in combinations(opens, len(opens) // 2):
            a = sum(1 << i for i in chosen)
            pairs.append((d | a, d | (o ^ a)))
    return np.asarray(sorted(pairs), dtype=np.int64).reshape(-1, 2)


class SparseHamiltonian(MaskedHamiltonian):
    """Physical H and S2 on explicit paired occupations, with the existing diagnostics API."""
    def __init__(self, h1, eri, norb, nelec, pairs, ecore=0.0, max_bytes=8 * 2**30):
        pairs = np.ascontiguousarray(pairs, dtype=np.int64)
        validate_occupations(pairs[:, 0], pairs[:, 1], norb, nelec)
        if nelec[0] != nelec[1] or not len(pairs):
            raise ValueError("nonempty Ms=0 space required")
        self.norb, self.nelec, self.ecore = norb, tuple(nelec), float(ecore)
        self.pairs, self.dim = pairs, len(pairs)
        self.backend = "sparse-pairs"
        lookup = Dict.empty(key_type=types.UniTuple(types.int64, 2), value_type=types.int64)
        for i, (a, b) in enumerate(pairs):
            lookup[(a, b)] = i
        if len(lookup) != len(pairs):
            raise ValueError("duplicate determinants")
        h1, eri = np.ascontiguousarray(h1, dtype=float), np.ascontiguousarray(eri, dtype=float)
        if h1.shape != (norb, norb) or eri.shape != (norb,) * 4:
            raise ValueError("Hamiltonian dimensions disagree")
        self.n_sigma, self.t_sigma = 0, 0.0
        t = time.time()
        matrices = []
        used = pairs.nbytes + 64 * len(pairs)  # conservative hash-table allowance
        for which in (0, 1):
            cnt = _count(pairs, norb, h1, eri, lookup, which)
            indptr = np.zeros(len(pairs) + 1, np.int64)
            np.cumsum(cnt, out=indptr[1:])
            nnz = int(indptr[-1])
            dtype = np.int32 if len(pairs) < 2**31 else np.int64
            used += nnz * (8 + np.dtype(dtype).itemsize) + indptr.nbytes
            if used > max_bytes:
                raise MemoryError(f"selected CSR storage needs about {used / 2**30:.2f} GiB")
            indices, data = np.empty(nnz, dtype), np.empty(nnz)
            _fill(pairs, norb, h1, eri, lookup, indptr, indices, data, which)
            matrices.append(CSR(indptr, indices, data))
        self.H, self.S2 = matrices
        self.hdiag = self.H.diagonal()
        self.t_build = time.time() - t

    def h(self, x):
        t = time.time()
        y = self.H.matvec(x)
        self.n_sigma += 1
        self.t_sigma += time.time() - t
        return y

    def ss(self, x):
        return self.S2.matvec(x)


def solve_sparse(h1, eri, norb, nelec, pairs, ecore=0.0, *, penalty=0.05,
                 max_bytes=8 * 2**30, **kwargs):
    pairs = np.asarray(pairs, dtype=np.int64)
    closed = complete(pairs[:, 0], pairs[:, 1], norb, nelec, max_determinants=len(pairs))
    if set(map(tuple, closed)) != set(map(tuple, pairs)):
        raise ValueError("space is not spin complete")
    op = SparseHamiltonian(h1, eri, norb, nelec, pairs, ecore, max_bytes)
    x, info = davidson(op, penalty=penalty, **kwargs)
    rec = dict(dimension=op.dim, solver=info, spin_closed=True, backend=op.backend,
               nnz=op.H.nnz, build_wall_s=op.t_build, **op.diagnostics(x))
    from .workflow import gate
    rec["gate"] = gate(rec)
    return x, op, rec
