"""Grow a pool-restricted space to a large target in fixed orbitals, then project (one pool per process)."""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from run_pools import U64, singles
from spsci import SCI, read_fcidump


def draw(A, B, c, N, power, rng):
    """N independent noiseless shots from |c|^power (power=2 is the state itself)."""
    p = np.abs(c) ** power
    k = rng.choice(len(c), N, p=p / p.sum())
    return A[k], B[k]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--pool", required=True, help="full | refSD | draw:<shots>:<power> | file:<npz with alphas, betas>")
    p.add_argument("--closure", type=int, default=1, help="rounds of single excitations added to sampled strings")
    p.add_argument("--carry", type=int, default=0, help="after a first growth to 100k, add the K heaviest strings per spin + singles")
    p.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
    p.add_argument("--target", type=int, default=3000000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--no-grow", action="store_true", help="only project the stored state")
    p.add_argument("--no-project", action="store_true")
    p.add_argument("--project-eps", type=float, default=0.0)
    p.add_argument("--mf-above", type=int, default=0, help="use matrix-free Davidson above this determinant count (low RAM)")
    p.add_argument("--warm-state", type=Path, default=None, help="warm-start growth from this large checkpoint (after computing pool+carry from --state)")
    p.add_argument("--tol", type=float, default=1e-5)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    t0 = time.time()
    log = lambda *x: print(f"[{time.time()-t0:7.1f}]", *x, flush=True)
    z = np.load(a.state)
    n, h, g, e0 = read_fcidump(a.fcidump)
    M = SCI(h, g, e0, z["u"], log)
    A, B, c = z["A"], z["B"], z["c"]
    lead = np.argmax(np.abs(c))
    r = dict(state=str(a.state), pool=a.pool, seed=a.seed, closure=a.closure, carry=a.carry)
    if a.no_grow:
        M.set_space(A, B, c)
        M.E = M.L.rayleigh(M.c) + e0
    else:
        x = y = None
        if a.pool == "refSD":
            x, y = (singles(singles(s[[lead]])) for s in (A, B))
        elif a.pool != "full":
            if a.pool.startswith("file:"):
                f = np.load(a.pool[5:])
                pa, pb = f["alphas"].astype(U64), f["betas"].astype(U64)
            else:
                _, N, pw = a.pool.split(":")
                pa, pb = draw(A, B, c, int(N), float(pw), np.random.default_rng(a.seed))
            r.update(distinct_alpha=len(np.unique(pa)), distinct_beta=len(np.unique(pb)))
            x, y = np.unique(pa), np.unique(pb)
            for _ in range(a.closure):
                x, y = singles(x), singles(y)
        if x is not None:
            M.set_space(A, B, c)
            M.solve(1e-4)
            i = M.ext(0, 2e-6, x, y, restrict=False)[2]
            r.update(n_alpha=len(x), n_beta=len(y), f=i["e2_pool"] / i["e2"])
            log(r)
            k = np.isin(A, x) & np.isin(B, y)  # seed: the leading 2,000 state determinants that lie in the pool
            A, B, c = A[k], B[k], c[k]
        if a.warm_state and (not a.carry or x is None):
            zw = np.load(a.warm_state)
            M.set_space(zw["A"], zw["B"], zw["c"])
            M.E = float(zw["E"]) if "E" in zw else M.L.rayleigh(M.c) + e0
            M.solve(tol=3e-4, maxit=1, matrix_free=bool(a.mf_above and len(M.A) > a.mf_above))
            r.update(warm_from=str(a.warm_state), warm_D=len(M.A), warm_E=M.E)
            log("warm-started", r)
            M.grow(a.target, x, y, tol=a.tol, mf_above=a.mf_above)
        else:
            o = np.argsort(-np.abs(c))[:2000]
            M.set_space(A[o], B[o], c[o])
            M.solve(3e-4)
            if a.carry and x is not None:
                M.grow(100000, x, y, mf_above=a.mf_above)
                new = []
                for S, pool in ((M.A, x), (M.B, y)):
                    q, inv = np.unique(S, return_inverse=True)
                    new.append(np.union1d(pool, singles(q[np.argsort(-np.bincount(inv, M.c ** 2))[:a.carry]])))
                r.update(E_first=M.E, f_first=r["f"])
                x, y = new
                i = M.ext(0, 2e-6, x, y, restrict=False)[2]
                r.update(n_alpha=len(x), n_beta=len(y), f=i["e2_pool"] / i["e2"])
                log("after carry-over", r)
            if a.warm_state:
                zw = np.load(a.warm_state)
                M.set_space(zw["A"], zw["B"], zw["c"])
                M.E = float(zw["E"]) if "E" in zw else M.L.rayleigh(M.c) + e0
                M.solve(tol=3e-4, maxit=1, matrix_free=bool(a.mf_above and len(M.A) > a.mf_above))
                r.update(warm_from=str(a.warm_state), warm_D=len(M.A), warm_E=M.E)
                log("warm-started after carry-over", r)
            M.grow(a.target, x, y, tol=a.tol, mf_above=a.mf_above)
    r.update(D=len(M.A), E=M.E, wall_grow_s=time.time() - t0)
    log(r)
    np.savez(a.out.with_suffix(".npz"), u=M.u, A=M.A, B=M.B, c=M.c, E=M.E)
    if not a.no_project:
        r.update(M.project(a.project_eps), wall_s=time.time() - t0)
    a.out.write_text(json.dumps(r, indent=1))
    log(json.dumps(r))


if __name__ == "__main__":
    main()
