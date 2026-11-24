"""PT2 string scoring (fe_select.pt2_select) against a brute-force sigma on 2Fe-2S. usage: python test_select.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import common
import fe_select as fs
from uhf_small import SmallUHF

H, cfg, _ = common.hamiltonian("fe2s2")
al, be, _ = common.load_pool(cfg["pools"]["500k"], 20)
SA, SB = common.counts(al, 15)[0], common.counts(be, 15)[0]
S = SmallUHF(H)
e, psi, (A, B), r = S.solve(SA[:24], SB[:20])
for spin in "ab":
    own = A if spin == "a" else B
    cand = np.sort(np.setdiff1d(np.unique(np.concatenate([fs.singles_doubles(int(x), 20) for x in own[:3]])), own)[:200])
    S2 = SmallUHF(H)
    if spin == "a":
        big = S2.build(np.concatenate([A, cand]), B)
        v = np.zeros((len(big["A"]), len(big["B"]))); v[np.searchsorted(big["A"], A)] = psi
        ix = np.searchsorted(big["A"], cand)
        sig = S2.matvec(v.ravel()).reshape(v.shape)[ix]; hd = big["hd"][ix]
    else:
        big = S2.build(A, np.concatenate([B, cand]))
        v = np.zeros((len(big["A"]), len(big["B"]))); v[:, np.searchsorted(big["B"], B)] = psi
        ix = np.searchsorted(big["B"], cand)
        sig = S2.matvec(v.ravel()).reshape(v.shape)[:, ix].T; hd = big["hd"][:, ix].T
    ref = -(sig ** 2 / (e - H.ecore - hd)).sum(axis=1)
    S.build(A, B)
    picks, tot = fs.pt2_select(S, psi, e, spin, cand, len(cand), nother=10 ** 6)
    assert list(cand[np.argsort(-ref)][:10]) == list(picks[:10])
    assert abs(tot + ref.sum()) < 1e-12, (tot, ref.sum())
    print(spin, "PT2 scoring matches brute force", tot)
