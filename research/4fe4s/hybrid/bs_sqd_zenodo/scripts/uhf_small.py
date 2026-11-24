"""Explicit Slater-Condon product-space solver for spin-unrestricted Hamiltonians.

For a product space A x B (alpha strings A, beta strings B):
  H = H_A (x) 1 + 1 (x) H_B + cross,   cross = sum_{pq,rs} (pq|rs)_ab E^a_pq (x) E^b_rs
H_A, H_B are dense same-spin Slater-Condon matrices. The cross term uses one-spin transition lists
(I, J, pq, sign) with E_pq including number operators. Two cross-term paths:
  dense   precomputes M[P,Q] = <P|V|Q>; fast, memory #P x #Q
  lowmem  contracts through the (pq) index one beta string at a time; memory ~ |A| x n^2
Strings are Python ints, bit k = orbital k. Validated against uhf_sci.UHFHam (pyscf kernels).
"""
import os

import numpy as np
import scipy.sparse as sp
from pyscf import lib


def occ_list(s, n):
    return [i for i in range(n) if s >> i & 1]


def sign_between(s, p, q):
    lo, hi = (p, q) if p < q else (q, p)
    mask = ((1 << hi) - 1) & ~((1 << (lo + 1)) - 1)
    return -1.0 if bin(s & mask).count("1") % 2 else 1.0


def apply_ex(s, p, q):
    """a+_p a_q |s>; returns (sign, new) or (0, None)."""
    if not (s >> q & 1):
        return 0.0, None
    if p == q:
        return 1.0, s
    if s >> p & 1:
        return 0.0, None
    return sign_between(s, p, q), (s ^ (1 << q)) | (1 << p)


def _popcount(x):
    return np.bitwise_count(x.astype(np.uint64)).astype(np.int64)


def spin_block(S, h, e, n):
    """Dense same-spin Hamiltonian over strings S and the one-spin transition list (I, J, pq, sign)."""
    K = len(S)
    S_int = [int(s) for s in S]
    Sarr = np.asarray(S_int, dtype=np.int64)
    Hs = np.zeros((K, K))
    occs = [occ_list(s, n) for s in S_int]
    J = np.einsum("iijj->ij", e)
    X = np.einsum("ijji->ij", e)
    ti, tj, tpq, tv = [], [], [], []
    for a in range(K):
        o = occs[a]
        Hs[a, a] = h[o, o].sum() + 0.5 * (J[np.ix_(o, o)].sum() - X[np.ix_(o, o)].sum())
        for p in o:
            ti.append(a); tj.append(a); tpq.append(p * n + p); tv.append(1.0)
    for a in range(K):
        sa = S_int[a]
        d = _popcount(Sarr[a + 1:] ^ sa)
        for off in np.nonzero(d == 2)[0]:
            b = a + 1 + int(off)
            sb = S_int[b]
            diff = sa ^ sb
            i = (sa & diff).bit_length() - 1
            x = (sb & diff).bit_length() - 1
            sg, _ = apply_ex(sa, x, i)
            val = h[x, i] + sum(e[x, i, j, j] - e[x, j, j, i] for j in occs[a] if j != i)
            Hs[b, a] = Hs[a, b] = sg * val
            ti += [b, a]; tj += [a, b]; tpq += [x * n + i, i * n + x]; tv += [sg, sg]
        for off in np.nonzero(d == 4)[0]:
            b = a + 1 + int(off)
            sb = S_int[b]
            diff = sa ^ sb
            ii = [k for k in range(n) if (sa & diff) >> k & 1]
            aa = [k for k in range(n) if (sb & diff) >> k & 1]
            s1, sg = sa, 1.0
            for d_ in ii:
                sg *= -1.0 if bin(s1 & ((1 << d_) - 1)).count("1") % 2 else 1.0
                s1 ^= 1 << d_
            for c_ in (aa[1], aa[0]):
                sg *= -1.0 if bin(s1 & ((1 << c_) - 1)).count("1") % 2 else 1.0
                s1 |= 1 << c_
            p, q = aa
            i0, j0 = ii
            Hs[b, a] = Hs[a, b] = sg * (e[p, i0, q, j0] - e[p, j0, q, i0])
    order = np.argsort(np.asarray(ti), kind="stable")
    T = dict(I=np.asarray(ti, dtype=np.int64)[order], J=np.asarray(tj, dtype=np.int64)[order],
             pq=np.asarray(tpq, dtype=np.int64)[order], s=np.asarray(tv)[order])
    L = sp.csr_matrix((T["s"], (np.arange(len(T["s"])), T["pq"])), shape=(len(T["s"]), n * n))
    return Hs, T, L


class SmallUHF:
    def __init__(self, ham, max_dense=None):
        self.h = ham  # uhf_sci.UHFHam (integrals)
        n = ham.norb
        self.V = np.ascontiguousarray(ham.eab.reshape(n * n, n * n))
        self.max_dense = float(os.environ.get("UHF_MAX_DENSE", 1.5e8)) if max_dense is None else max_dense
        self.Msize = None
        self.mode = None

    def build(self, A, B):
        n = self.h.norb
        A = sorted(set(int(x) for x in A))
        B = sorted(set(int(x) for x in B))
        HA, TA, LA = spin_block(A, self.h.h1a, self.h.eaa, n)
        HB, TB, LB = spin_block(B, self.h.h1b, self.h.ebb, n)
        self._LA, self._LB, self._IA, self._IB = LA, LB, TA["I"], TB["I"]
        nP, nQ = len(TA["s"]), len(TB["s"])
        self.Msize = (nP, nQ)
        OA = np.array([[s >> k & 1 for k in range(n)] for s in A], dtype=float)
        OB = np.array([[s >> k & 1 for k in range(n)] for s in B], dtype=float)
        Vd = self.V.reshape(n, n, n, n)[np.arange(n), np.arange(n)][:, np.arange(n), np.arange(n)]
        hd = np.diag(HA)[:, None] + np.diag(HB)[None, :] + OA @ Vd @ OB.T
        self.sys = dict(A=np.array(A, dtype=np.int64), B=np.array(B, dtype=np.int64), HA=HA, HB=HB, hd=hd,
                        TA=TA, TB=TB, JA=TA["J"], JB=TB["J"])
        if nP * nQ <= self.max_dense:
            self.mode = "dense"
            LAV = np.asarray(LA @ self.V)
            M = np.empty((nP, nQ))
            for i0 in range(0, nP, 2000):
                M[i0:i0 + 2000] = np.asarray(LB @ LAV[i0:i0 + 2000].T).T
            self.sys.update(M=M,
                            RA=sp.csr_matrix((np.ones(nP), (TA["I"], np.arange(nP))), shape=(len(A), nP)),
                            RB=sp.csr_matrix((np.ones(nQ), (TB["I"], np.arange(nQ))), shape=(len(B), nQ)))
        else:
            self.mode = "lowmem"
            bounds = np.searchsorted(TB["I"], np.arange(len(B) + 1))
            self.sys.update(qb=bounds, VT=np.ascontiguousarray(self.V.T))
        return self.sys

    def matvec(self, c):
        s = self.sys
        nA, nB = len(s["A"]), len(s["B"])
        C = c.reshape(nA, nB)
        out = s["HA"] @ C + C @ s["HB"].T
        if self.mode == "dense":
            G = C[s["JA"]][:, s["JB"]]
            out += s["RA"] @ (s["RB"] @ (s["M"] * G).T).T
            return out.ravel()
        TA, TB, qb, VT = s["TA"], s["TB"], s["qb"], s["VT"]
        X = C[:, TB["J"]] * TB["s"]  # (nA, #Q)
        for k in range(nB):
            q0, q1 = qb[k], qb[k + 1]
            if q0 == q1:
                continue
            Z = X[:, q0:q1] @ VT[TB["pq"][q0:q1]]  # (nA, n2): sum_rs V[pq,rs] X[J,(k,rs)]
            vals = TA["s"] * Z[TA["J"], TA["pq"]]
            out[:, k] += np.bincount(TA["I"], weights=vals, minlength=nA)
        return out.ravel()

    def solve(self, A, B, tol=1e-9, max_cycle=400, max_space=30, ci0=None):
        s = self.build(A, B)
        hd = s["hd"].ravel()
        if ci0 is None:
            ci0 = np.zeros_like(hd)
            ci0[np.argmin(hd)] = 1.0
        prec = lambda x, e, *a: x / (hd - e + 1e-4)
        e, c = lib.davidson(self.matvec, ci0, prec, tol=tol, max_cycle=max_cycle, max_space=max_space)
        r = float(np.linalg.norm(self.matvec(c) - e * c))
        return e + self.h.ecore, c.reshape(len(s["A"]), len(s["B"])), (s["A"], s["B"]), r
