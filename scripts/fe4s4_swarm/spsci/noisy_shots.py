"""Apply the crude 21.2% bit-flip noise model to a fresh noiseless draw of the design circuit; keep valid shots only."""
import sys

import numpy as np

from design_circuit import evolve, single_amplitudes
from run_pools import U64, bits

design, raw, seed, boost, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
d, rng = np.load(design), np.random.default_rng(seed)
k = np.argmax(np.abs(d["c"]))
ra, rb = d["A"][k], d["B"][k]
s = []
for r, gl in ((ra, single_amplitudes(d["A"], d["B"], d["c"], ra, rb)), (rb, single_amplitudes(d["B"], d["A"], d["c"], rb, ra))):
    S, v = evolve(r, [(i, x, np.arctan(min(boost * t, 1.0))) for t, i, x in gl[:47]])
    s.append(S[rng.choice(len(S), raw, p=v ** 2)])
for j in np.where(rng.random(raw) < 0.212)[0]:
    for q in rng.choice(72, rng.integers(1, 4), replace=False):
        s[q // 36][j] ^= U64(1) << U64(int(q) % 36)
ok = (bits(s[0]).sum(1) == 27) & (bits(s[1]).sum(1) == 27)
np.savez(out, alphas=s[0][ok], betas=s[1][ok], raw=raw)
print("raw", raw, "valid", ok.sum(), "distinct", len(np.unique(s[0][ok])), len(np.unique(s[1][ok])))
