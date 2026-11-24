"""Perturbative (second-order) string selection for product spaces, built on uhf_small.

score(a') = sum_{b in Btop} |<a' b|H|Psi>|^2 / (E0 - H_{a'b,a'b})  for candidate alpha strings a' not in A
(beta selection uses the same code with spins swapped).
"""
import itertools

import numpy as np
import scipy.sparse as sp

from uhf_small import apply_ex, occ_list


def popcount(x):
    return np.bitwise_count(x.astype(np.uint64)).astype(np.int64)


def singles_doubles(s, n):
    occ = [i for i in range(n) if s >> i & 1]
    vir = [i for i in range(n) if not s >> i & 1]
    out = [s ^ (1 << i) ^ (1 << a) for i in occ for a in vir]
    out += [s ^ (1 << i) ^ (1 << j) ^ (1 << a) ^ (1 << b)
            for i, j in itertools.combinations(occ, 2) for a, b in itertools.combinations(vir, 2)]
    return out


def rect(cand, S, h, e, n):
    """Same-spin <cand|H|S> (dense) and single-excitation transition list cand<-S."""
    c = np.asarray(cand, dtype=np.int64)
    s = np.asarray(S, dtype=np.int64)
    Hr = np.zeros((len(c), len(s)))
    ti, tj, tpq, tv = [], [], [], []
    for j, sj in enumerate(s):
        d = popcount(c ^ sj)
        for i in np.nonzero(d == 2)[0]:
            sa, sb = int(sj), int(c[i])
            diff = sa ^ sb
            ii = (sa & diff).bit_length() - 1
            x = (sb & diff).bit_length() - 1
            sg, new = apply_ex(sa, x, ii)
            oa = occ_list(sa, n)
            val = h[x, ii] + sum(e[x, ii, k, k] - e[x, k, k, ii] for k in oa if k != ii)
            Hr[i, j] = sg * val
            ti.append(i); tj.append(j); tpq.append(x * n + ii); tv.append(sg)
        for i in np.nonzero(d == 4)[0]:
            sa, sb = int(sj), int(c[i])
            diff = sa ^ sb
            hh = [k for k in range(n) if (sa & diff) >> k & 1]
            pp = [k for k in range(n) if (sb & diff) >> k & 1]
            s1, sg = sa, 1.0
            for d_ in hh:
                sg *= -1.0 if bin(s1 & ((1 << d_) - 1)).count("1") % 2 else 1.0
                s1 ^= 1 << d_
            for c_ in (pp[1], pp[0]):
                sg *= -1.0 if bin(s1 & ((1 << c_) - 1)).count("1") % 2 else 1.0
                s1 |= 1 << c_
            p, q = pp
            i0, j0 = hh
            Hr[i, j] = sg * (e[p, i0, q, j0] - e[p, j0, q, i0])
    L = sp.csr_matrix((tv, (np.arange(len(tv)), tpq)), shape=(len(tv), n * n))
    return Hr, np.array(ti, dtype=np.int64), np.array(tj, dtype=np.int64), L


def diag_same(strs, h, e, n):
    O = np.array([[s >> k & 1 for k in range(n)] for s in strs], dtype=float)
    J = np.einsum("iijj->ij", e)
    X = np.einsum("ijji->ij", e)
    return O @ np.diag(h) + 0.5 * np.einsum("ai,ij,aj->a", O, J - X, O), O


def pt2_select(solver, psi, e0, spin, cand, add, nother=64):
    """Return `add` candidate strings for `spin` ('a' or 'b') ranked by second-order energy."""
    hm = solver.h
    s = solver.sys
    n = hm.norb
    if spin == "a":
        S, O_other = s["A"], s["B"]
        h, e, he, eo = hm.h1a, hm.eaa, hm.h1b, hm.ebb
        V = solver.V
        P = psi
        Hoth = s["HB"]
        IQ, JQ, RQ = None, s["JB"], s["RB"]
        Lfull = solver._LB
        IQrows = solver._IB
    else:
        S, O_other = s["B"], s["A"]
        h, e, he, eo = hm.h1b, hm.ebb, hm.h1a, hm.eaa
        V = solver.V.T
        P = psi.T
        Hoth = s["HA"]
        Lfull = solver._LA
        IQrows = solver._IA
        JQ = s["JA"]
    cand = np.setdiff1d(np.asarray(cand, dtype=np.int64), S)
    w_other = (P ** 2).sum(axis=0)
    top = np.sort(np.argsort(-w_other)[:nother])
    Hr, ti, tj, Lr = rect(cand, S, h, e, n)
    sig = Hr @ P[:, top]
    # cross term: sigma[a',b] += sum_{P:a'<-a} sum_{Q:b<-b''} (L_P V L_Q^T) Psi[a, b'']
    W = Lr @ V  # (#P, n2)
    for col, b in enumerate(top):
        rows = np.nonzero(IQrows == b)[0]
        Zb = P[:, JQ[rows]] @ Lfull[rows].toarray()  # (|S|, n2)
        contrib = np.einsum("pk,pk->p", W, Zb[tj])
        np.add.at(sig[:, col], ti, contrib)
    dc, Oc = diag_same(cand, h, e, n)
    Ob = np.array([[int(O_other[b]) >> k & 1 for k in range(n)] for b in top], dtype=float)
    Vd = V.reshape(n, n, n, n)[np.arange(n), np.arange(n)][:, np.arange(n), np.arange(n)]
    hdd = dc[:, None] + np.diag(Hoth)[top][None, :] + Oc @ Vd @ Ob.T
    ept = sig ** 2 / (e0 - hm.ecore - hdd)
    score = -ept.sum(axis=1)
    order = np.argsort(-score)[:add]
    return cand[order], float(-score.sum())
