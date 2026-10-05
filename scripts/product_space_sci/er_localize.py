"""Edmiston-Ruedenberg localization of active orbitals using only the active-space ERIs.

Used to split the 2Fe-2S CAS(30e,20o) orbitals into 10 Fe-3d-like (large (ii|ii))
and 10 S-3p-like orbitals. Any active-active rotation leaves the CAS spectrum unchanged.
"""
import numpy as np


def er_localize(eri, sweeps=60, tol=1e-10, verbose=False):
    n = eri.shape[0]
    U = np.eye(n)
    g = eri.copy()
    th = np.linspace(0, np.pi / 2, 721)[:-1]
    c, s = np.cos(th), np.sin(th)
    vi = np.stack([c, s], 1)
    vj = np.stack([-s, c], 1)
    prev = sum(g[i, i, i, i] for i in range(n))
    for sw in range(sweeps):
        for i in range(n):
            for j in range(i + 1, n):
                idx = [i, j]
                sub = g[np.ix_(idx, idx, idx, idx)]
                fi = np.einsum("tp,tq,tr,ts,pqrs->t", vi, vi, vi, vi, sub)
                fj = np.einsum("tp,tq,tr,ts,pqrs->t", vj, vj, vj, vj, sub)
                k = int(np.argmax(fi + fj))
                if k == 0:
                    continue
                Rs = np.array([[c[k], -s[k]], [s[k], c[k]]])
                for ax in range(4):
                    g = np.moveaxis(g, ax, 0)
                    g[idx] = np.tensordot(Rs.T, g[idx], axes=1)
                    g = np.moveaxis(g, 0, ax)
                U[:, idx] = U[:, idx] @ Rs
        cur = sum(g[i, i, i, i] for i in range(n))
        if verbose:
            print("ER sweep", sw, cur, flush=True)
        if abs(cur - prev) < tol:
            break
        prev = cur
    return U
