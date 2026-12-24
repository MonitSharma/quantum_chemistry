"""Design a shallow number-conserving 72-qubit circuit from a small classical SCI state and score its noiseless shots.

The circuit is the reference determinant followed by Givens (XY) rotations i->a inside each spin register, 2 two-qubit
gates each, ordered by |c_ia/c_0|. Each register evolves alone, so the noiseless circuit is classically simulable: any
energy it helps to reach is NOT evidence of quantum advantage. Jordan-Wigner strings are dropped (qubit excitations).
"""
import argparse
import json
from pathlib import Path

import numpy as np

from run_pools import U64, bits, singles
from spsci import SCI, read_fcidump


def single_amplitudes(A, B, c, ref_a, ref_b):
    """|c_ia/c_0| of the spin-up single excitations, and the reference weight."""
    k0 = np.where((A == ref_a) & (B == ref_b))[0][0]
    sel = (B == ref_b) & (bits(A ^ ref_a).sum(1) == 2)
    out = []
    for s, v in zip(A[sel], c[sel]):
        d = int(s ^ ref_a)
        i, a = int(d & int(ref_a)).bit_length() - 1, int(d & int(s)).bit_length() - 1
        out.append((abs(v / c[k0]), i, a))
    return sorted(out, reverse=True)


def evolve(ref, gates, cut=1e-5):
    """Exact sparse statevector of one 36-qubit register (amplitudes below `cut` dropped)."""
    S, v = np.array([ref], U64), np.ones(1)
    for i, a, th in gates:
        mi, ma = U64(1) << U64(i), U64(1) << U64(a)
        hi, ha = (S & mi) != 0, (S & ma) != 0
        mv = hi != ha
        sgn = np.where(hi[mv], 1.0, -1.0)
        S2 = np.r_[S, S[mv] ^ (mi | ma)]
        v2 = np.r_[np.where(mv, np.cos(th) * v, v), sgn * np.sin(th) * v[mv]]
        S, inv = np.unique(S2, return_inverse=True)
        v = np.bincount(inv, v2)
        k = np.abs(v) > cut
        S, v = S[k], v[k]
    return S, v / np.linalg.norm(v)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--design-state", type=Path, required=True, help="small classical state that sets the circuit")
    p.add_argument("--score-state", type=Path, required=True)
    p.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
    p.add_argument("--givens", default="24,47,70", help="Givens gates per spin register")
    p.add_argument("--boost", default="1,2")
    p.add_argument("--shots", default="2400", help="valid shots")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    z, d = np.load(a.score_state), np.load(a.design_state)
    n, h, g, e0 = read_fcidump(a.fcidump)
    M = SCI(h, g, e0, z["u"], log=lambda *x: None)
    M.set_space(z["A"], z["B"], z["c"])
    M.solve(1e-4)
    k = np.argmax(np.abs(d["c"]))
    ra, rb = d["A"][k], d["B"][k]
    ga, gb = single_amplitudes(d["A"], d["B"], d["c"], ra, rb), single_amplitudes(d["B"], d["A"], d["c"], rb, ra)
    res = []

    def score(name, pa, pb, **kw):
        x, y = singles(pa), singles(pb)
        i = M.ext(0, 2e-6, x, y, restrict=False)[2]
        r = dict(name=name, distinct=(len(np.unique(pa)), len(np.unique(pb))), pool=(len(x), len(y)), f=round(i["e2_pool"] / i["e2"], 4), **kw)
        res.append(r)
        print(json.dumps(r), flush=True)
        a.out.write_text(json.dumps(res, indent=1))

    rng = np.random.default_rng(7)
    score("reference S+D, no shots", singles(np.array([ra])), singles(np.array([rb])))
    for N in map(int, a.shots.split(",")):
        for pw in (2, 1):
            q = np.abs(M.c) ** pw
            s = rng.choice(len(q), N, p=q / q.sum())
            score(f"state itself |c|^{pw}", M.A[s], M.B[s], shots=N)
        for G in map(int, a.givens.split(",")):
            for bst in map(float, a.boost.split(",")):
                P = []
                for ref, gl in ((ra, ga), (rb, gb)):
                    S, v = evolve(ref, [(i, x, np.arctan(min(bst * t, 1.0))) for t, i, x in gl[:G]])
                    P.append(S[rng.choice(len(S), N, p=v ** 2)])
                nz = 4 * G
                score(f"circuit {G} Givens/spin x{bst:g}", *P, shots=N, zz=nz, hqc_per_shot=round((14 * nz + 5 * 72) / 5000, 3))
                np.savez(a.out.parent / f"circ_G{G}_b{bst:g}_N{N}.npz", alphas=P[0], betas=P[1])


if __name__ == "__main__":
    main()
