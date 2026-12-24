"""How much can a small shot pool carry? Pool share f of E2 and pool-restricted energies, with matched controls."""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from run_spsci import NE
from spsci import SCI, read_fcidump

U64 = np.uint64


def bits(s, n=36):
    return ((s[:, None] >> np.arange(n, dtype=U64)) & U64(1)).astype(np.int8)


def pack(b):
    return (b.astype(U64) << np.arange(b.shape[1], dtype=U64)).sum(1, dtype=U64)


def singles(s):
    """Strings plus every single excitation of them."""
    b = bits(np.unique(s))
    out = [pack(b)]
    for i in range(36):
        for a in range(36):
            k = (b[:, i] == 1) & (b[:, a] == 0)
            if k.any():
                out.append(pack(b[k]) ^ (U64(1) << U64(i)) ^ (U64(1) << U64(a)))
    return np.unique(np.concatenate(out))


def shuffle(s, rng):
    """Curveball shuffle: keeps the electron number of each string and each orbital's total occupation."""
    b = bits(s).astype(bool)
    for _ in range(20 * len(b)):
        i, j = rng.choice(len(b), 2, replace=False)
        x, y = np.where(b[i] & ~b[j])[0], np.where(b[j] & ~b[i])[0]
        if len(x) == 0:
            continue
        z = rng.permutation(np.r_[x, y])
        b[i, np.r_[x, y]] = False
        b[j, np.r_[x, y]] = False
        b[i, z[:len(x)]] = True
        b[j, z[len(x):]] = True
    return pack(b)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--shots", type=Path, help="measured strings, used as occupation strings of the state's orbitals")
    p.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
    p.add_argument("--target", type=int, default=100000)
    p.add_argument("--ideal", default="400,3000,30000,1000000")
    p.add_argument("--eps", type=float, default=2e-6)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    t0 = time.time()
    z = np.load(a.state)
    n, h, g, e0 = read_fcidump(a.fcidump)
    M = SCI(h, g, e0, z["u"], log=lambda *x: None)
    M.set_space(z["A"], z["B"], z["c"])
    M.solve(1e-5)
    A, B, c, E = M.A, M.B, M.c, M.E
    lead = np.argmax(np.abs(c))
    ref = (A[lead], B[lead])
    rng = np.random.default_rng(20261224)
    pools = {}
    if a.shots:
        s = np.load(a.shots)
        sa, sb = s["alphas"].astype(U64), s["betas"].astype(U64)
        k = (bits(sa).sum(1) == NE) & (bits(sb).sum(1) == NE)
        sa, sb = np.repeat(sa[k], s["counts"][k]), np.repeat(sb[k], s["counts"][k])
        pools["helios394"] = (sa, sb)
        for q in range(3):
            pools[f"helios394_shuffled{q}"] = (shuffle(sa, rng), shuffle(sb, rng))
    for N in map(int, a.ideal.split(",")):
        k = rng.choice(len(c), N, p=c ** 2)
        pools[f"ideal{N}"] = (A[k], B[k])
    pools["reference_det_only"] = (np.array([ref[0]]), np.array([ref[1]]))
    out = dict(state=str(a.state), D=len(c), E_state=E, runs=[])
    print("state", len(c), E, flush=True)
    for name, (pa, pb) in pools.items():
        for closed in (False, True):
            if closed and len(np.unique(pa)) > 6000:
                continue
            x, y = (singles(pa), singles(pb)) if closed else (np.unique(pa), np.unique(pb))
            if name == "reference_det_only" and closed:
                x, y = singles(x), singles(y)  # singles and doubles of one determinant: no samples at all
            M.set_space(A, B, c)
            M.c, M.E = c, E
            i = M.ext(0, a.eps, x, y, restrict=False)[2]
            inside = np.isin(A, x) & np.isin(B, y)
            r = dict(pool=name + ("+singles" if closed else ""), n_alpha=len(x), n_beta=len(y), pairs=len(x) * len(y),
                     f=i["e2_pool"] / i["e2"], state_weight_inside=float((c[inside] ** 2).sum()))
            if len(x) * len(y) > 1:  # start from the lowest-energy measured pair, or the reference if it is in the pool
                if ref[0] in x and ref[1] in y:
                    s0 = (np.array([ref[0]]), np.array([ref[1]]))
                else:
                    d = np.zeros(len(pa))
                    M.L.diagonal(len(pa), np.ascontiguousarray(pa), np.ascontiguousarray(pb), d)
                    s0 = (pa[[np.argmin(d)]], pb[[np.argmin(d)]])
                M.set_space(*s0)
                M.solve()
                M.grow(min(a.target, len(x) * len(y)), x, y)
                r.update(D=len(M.A), E=M.E, **M.project(0.0))
            out["runs"].append(r)
            print(f"[{time.time()-t0:6.1f}]", json.dumps(r), flush=True)
            a.out.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
