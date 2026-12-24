"""Linear cross-entropy score of kept shots against the ideal circuit: 1 for ideal sampling, near 0 for unrelated strings.

Score = mean ideal probability of the kept shots / its value under ideal sampling, with a bootstrap standard error. The two spin registers
are independent in the ideal circuit, so the joint probability is a product. The scatter of an ideal sample of the same size is also given.
"""
import json
import sys
from pathlib import Path

import numpy as np

from design_circuit import evolve
from run_pools import U64

info, rng = json.loads(Path(sys.argv[1]).read_text())["info"], np.random.default_rng(0)
T = []
for k in ("alpha", "beta"):
    S, v = evolve(U64(info[f"ref_{k}"]), [(int(i), int(x), t) for i, x, t in info[f"gates_{k}"]], cut=0)
    o = np.argsort(S)
    T.append((S[o], v[o] ** 2 / (v ** 2).sum()))
norm = np.prod([(p ** 2).sum() for _, p in T])


def prob(S, p, s):
    i = np.minimum(np.searchsorted(S, s), len(S) - 1)
    return np.where(S[i] == s, p[i], 0.0)


for f in sys.argv[2:]:
    z = np.load(f)
    a, b = z["alphas"].astype(U64), z["betas"].astype(U64)
    ok = (np.bitwise_count(a) == 27) & (np.bitwise_count(b) == 27)
    pa, pb = prob(*T[0], a[ok]), prob(*T[1], b[ok])
    x, n = pa * pb / norm, int(ok.sum())
    se = x[rng.integers(0, n, (4000, n))].mean(1).std()
    y = np.sqrt((np.prod([(p ** 3).sum() for _, p in T]) / norm ** 2 - 1) / n)  # exact standard error for ideal sampling
    print(f"{Path(f).name:38s} n={n:4d} joint score {x.mean():.3f} +- {se:.3f} (ideal sample of this size scatters by {y:.3f}) | "
          f"alpha {pa.mean() / (T[0][1] ** 2).sum():.3f} beta {pb.mean() / (T[1][1] ** 2).sum():.3f} | possible in ideal circuit {np.mean((pa > 1e-14) & (pb > 1e-14)):.3f}")
