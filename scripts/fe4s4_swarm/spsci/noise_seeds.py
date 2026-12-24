"""Seed and noise sensitivity of the G=47, x2 circuit pool, plus a structureless control. f after one closure, and
E at D=100k and f after carry-over of 1,000 strings per spin.

Noise model (crude): each shot is corrupted with probability 0.212 (Helios-1, Nov 2026: 394/500 in sector). A corrupted
shot gets 1-3 random bit flips over 72 bits; shots outside (27,27) are dropped, in-sector corrupted ones are kept."""
import json
import sys
from pathlib import Path

import numpy as np

from design_circuit import evolve, single_amplitudes
from run_pools import U64, bits, singles
from spsci import SCI, read_fcidump

raw, out = int(sys.argv[1]), Path(sys.argv[2])
z, d = np.load("runs/p2b12_100k.npz"), np.load("runs/p2b12_25k.npz")
n, h, g, e0 = read_fcidump("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
M = SCI(h, g, e0, z["u"], log=lambda *x: None)
A, B, c = z["A"], z["B"], z["c"]
k = np.argmax(np.abs(d["c"]))
ra, rb = d["A"][k], d["B"][k]
P = [evolve(r, [(i, x, np.arctan(min(2 * t, 1.0))) for t, i, x in gl[:47]])
     for r, gl in ((ra, single_amplitudes(d["A"], d["B"], d["c"], ra, rb)), (rb, single_amplitudes(d["B"], d["A"], d["c"], rb, ra)))]
res = []
for seed in range(3):
    for kind in ("ideal", "noisy", "random excitations"):
        rng = np.random.default_rng(100 + seed)
        s = [S[rng.choice(len(S), raw, p=v ** 2)] for S, v in P]
        if kind == "random excitations":  # same excitation-rank distribution, uniformly random orbitals
            t = []
            for S, r in zip(s, (ra, rb)):
                b0 = bits(np.array([r]))[0]
                o, v = np.where(b0 == 1)[0], np.where(b0 == 0)[0]
                rank = bits(S & r).sum(1)
                t.append(np.array([int(r) ^ sum(1 << int(q) for q in np.r_[rng.choice(o, 27 - m, False), rng.choice(v, 27 - m, False)]) for m in rank], U64))
            s = t
        if kind == "noisy":
            bad = np.where(rng.random(raw) < 0.212)[0]
            for j in bad:
                for q in rng.choice(72, rng.integers(1, 4), replace=False):
                    s[q // 36][j] ^= U64(1) << U64(int(q) % 36)
            ok = (bits(s[0]).sum(1) == 27) & (bits(s[1]).sum(1) == 27)
            s = [x[ok] for x in s]
        x, y = singles(s[0]), singles(s[1])
        M.set_space(A, B, c)
        M.solve(1e-4)
        i = M.ext(0, 2e-6, x, y, restrict=False)[2]
        r = dict(kind=kind, seed=seed, raw=raw, valid=len(s[0]), distinct=(len(np.unique(s[0])), len(np.unique(s[1]))), f=round(i["e2_pool"] / i["e2"], 4))
        M.set_space(np.array([ra]), np.array([rb]), np.ones(1))
        M.solve()
        M.grow(100000, x, y)
        r["E_100k"] = round(M.E, 6)
        new = []
        for S, pool in ((M.A, x), (M.B, y)):
            q, inv = np.unique(S, return_inverse=True)
            new.append(np.union1d(pool, singles(q[np.argsort(-np.bincount(inv, M.c ** 2))[:1000]])))
        i = M.ext(0, 2e-6, *new, restrict=False)[2]
        r["f_carry"] = round(i["e2_pool"] / i["e2"], 4)
        res.append(r)
        print(json.dumps(r), flush=True)
        out.write_text(json.dumps(res, indent=1))
