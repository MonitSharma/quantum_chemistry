"""Compare returned shots with the ideal distribution of the submitted circuit.

Criteria fixed before any emulator data was seen (24 December 2026):
  1. all requested shots are parsed;
  2. valid fraction (27 alpha, 27 beta) is above 0.60 (the November noisy emulator run gave 0.74, the rough model assumes 0.82);
  3. bit order: mean orbital occupations of valid shots correlate with the ideal ones above 0.95, per spin, and better than reversed
     or spin-swapped order;
  4. the share of valid strings that the ideal circuit can produce is above 0.75 per spin.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from design_circuit import evolve
from run_pools import U64, bits

p = argparse.ArgumentParser()
p.add_argument("--circuit", type=Path, required=True)
p.add_argument("--shots", type=Path, required=True)
p.add_argument("--requested", type=int, required=True)
p.add_argument("--out", type=Path)
a = p.parse_args()
info, z = json.loads(a.circuit.read_text())["info"], np.load(a.shots)
w = z["counts"].astype(int)
s = [np.repeat(z[k].astype(U64), w) for k in ("alphas", "betas")]
ok = (bits(s[0]).sum(1) == 27) & (bits(s[1]).sum(1) == 27)
r = dict(requested=a.requested, parsed=len(ok), valid=int(ok.sum()), valid_fraction=float(ok.mean()))
ideal = []
for k in ("alpha", "beta"):
    S, v = evolve(U64(info[f"ref_{k}"]), [(int(i), int(x), t) for i, x, t in info[f"gates_{k}"]], cut=0)
    ideal.append((S, v ** 2, (v ** 2) @ bits(S)))
good = r["parsed"] == a.requested and r["valid_fraction"] > 0.60
corr = lambda x, y: float(np.corrcoef(x, y)[0, 1])
for j, k in enumerate(("alpha", "beta")):
    m = s[j][ok]
    S, q, occ = ideal[j]
    o = bits(m).mean(0)
    c = dict(occupation_corr=corr(o, occ), reversed_corr=corr(o[::-1], occ), swapped_corr=corr(o, ideal[1 - j][2]),
             in_ideal_support=float(np.isin(m, S[q > 1e-12]).mean()), distinct=len(np.unique(m)),
             reference_fraction=float((m == U64(info[f"ref_{k}"])).mean()), ideal_reference_fraction=float(q[S == U64(info[f"ref_{k}"])].sum()),
             mean_excitations=float((bits(m ^ U64(info[f"ref_{k}"])).sum(1) / 2).mean()),
             ideal_mean_excitations=float(q @ (bits(S ^ U64(info[f"ref_{k}"])).sum(1) / 2)))
    r[k] = c
    good &= c["occupation_corr"] > 0.95 and c["occupation_corr"] > max(c["reversed_corr"], c["swapped_corr"]) and c["in_ideal_support"] > 0.75
r["PASS"] = bool(good)
print(json.dumps(r, indent=1))
if a.out:
    a.out.write_text(json.dumps(r, indent=1))
