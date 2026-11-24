"""Edmiston-Ruedenberg localization of FCIDUMP orbitals (Jacobi sweeps) + Fe-fragment grouping.

usage: python -I er_localize.py FCIDUMP OUT_L.npy OUT_GROUPS.json
Picks the 10 most compact orbitals (largest (ii|ii)) as Fe 3d and splits them into two
groups of 5 by maximum intra-group Coulomb (ii|jj).
"""
import itertools
import json
import sys

import numpy as np
from pyscf import ao2mo, tools


def rot4(eri, U):
    return np.einsum("pi,qj,rk,sl,pqrs->ijkl", U, U, U, U, eri, optimize=True)


def main():
    c = tools.fcidump.read(sys.argv[1])
    n = c["NORB"]
    eri = ao2mo.restore(1, c["H2"], n)
    U = np.eye(n)
    cur = eri.copy()
    for sweep in range(60):
        changed = 0.0
        for i, j in itertools.combinations(range(n), 2):
            idx = [i, j]
            sub = cur[np.ix_(idx, idx, idx, idx)]

            def obj(t):
                R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
                s = np.einsum("pa,qb,rc,sd,pqrs->abcd", R, R, R, R, sub)
                return s[0, 0, 0, 0] + s[1, 1, 1, 1]

            ts = np.linspace(0, np.pi / 2, 33)[:-1]
            vals = [obj(t) for t in ts]
            k = int(np.argmax(vals))
            if vals[k] - vals[0] > 1e-12:
                # refine
                lo, hi = ts[k] - np.pi / 64, ts[k] + np.pi / 64
                for _ in range(40):
                    m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
                    if obj(m1) < obj(m2):
                        lo = m1
                    else:
                        hi = m2
                t = 0.5 * (lo + hi)
                if obj(t) - vals[0] > 1e-12:
                    G = np.eye(n)
                    G[i, i] = G[j, j] = np.cos(t)
                    G[i, j], G[j, i] = -np.sin(t), np.sin(t)
                    U = U @ G
                    cur = rot4(eri, U)
                    changed += obj(t) - vals[0]
        tot = sum(cur[k, k, k, k] for k in range(n))
        print("sweep", sweep, "sum(ii|ii)", round(tot, 8), "gain", changed, flush=True)
        if changed < 1e-9:
            break
    selfJ = np.array([cur[k, k, k, k] for k in range(n)])
    order = np.argsort(-selfJ)
    fe = sorted(order[:10].tolist())
    J = np.array([[cur[a, a, b, b] for b in range(n)] for a in range(n)])
    best = None
    for A in itertools.combinations(fe, 5):
        B = [x for x in fe if x not in A]
        sc = sum(J[a, b] for a in A for b in A if a < b) + sum(J[a, b] for a in B for b in B if a < b)
        if best is None or sc > best[0]:
            best = (sc, list(A), B)
    others = [x for x in range(n) if x not in fe]
    groups = {"fe1": [int(x) for x in best[1]], "fe2": [int(x) for x in best[2]],
              "rest": [int(x) for x in others], "up": ["fe1"], "down": ["fe2"]}
    print("selfJ", np.round(selfJ[order], 4).tolist())
    print("groups", groups)
    np.save(sys.argv[2], U)
    open(sys.argv[3], "w").write(json.dumps(groups))


if __name__ == "__main__":
    main()
