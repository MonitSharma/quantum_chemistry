"""Regression checks: pyscf-kernel UHF SCI vs pyscf direct_uhf FCI vs explicit solver (dense and lowmem),
pool decoding, and BS-UHF reference energies. usage: python test_solvers.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from pyscf.fci import cistring, direct_uhf
import common
from uhf_sci import from_rhf_integrals
from uhf_small import SmallUHF

rng = np.random.default_rng(3)
n, ne = 7, (4, 3)
h1 = rng.normal(size=(n, n)); h1 = h1 + h1.T
a = rng.normal(size=(n,) * 4) * 0.1
e = a + a.transpose(1, 0, 2, 3); e = e + e.transpose(0, 1, 3, 2); e = e + e.transpose(2, 3, 0, 1)
Ua, Ub = (np.linalg.qr(rng.normal(size=(n, n)))[0] for _ in range(2))
H = from_rhf_integrals(h1, e, Ua, Ub, n, ne)
efci = direct_uhf.kernel((H.h1a, H.h1b), (H.eaa, H.eab, H.ebb), n, ne, tol=1e-12)[0]
sa, sb = cistring.make_strings(range(n), 4), cistring.make_strings(range(n), 3)
for mx in (1e12, 0):
    S = SmallUHF(H, max_dense=mx)
    ex = S.solve(sa, sb, tol=1e-12)[0]
    assert abs(ex - efci) < 1e-10, (S.mode, ex, efci)
    A, B = rng.choice(sa, 15, replace=False), rng.choice(sb, 12, replace=False)
    e1 = H.solve((A, B), tol=1e-12)[0]
    e2 = S.solve(A, B, tol=1e-12)[0]
    assert abs(e1 - e2) < 1e-10, (S.mode, e1, e2)
    print("random system ok:", S.mode)
for name in ("fe2s2", "fe4s4"):
    Hm, cfg, _ = common.hamiltonian(name)
    REF = (1 << cfg["ne"]) - 1
    eref = SmallUHF(Hm).solve([REF], [REF])[0]
    assert abs(eref - cfg["e_bsuhf"]) < 1e-6, (name, eref)
    al, be, _ = common.load_pool(list(cfg["pools"].values())[0], cfg["n"])
    print(name, "BS-UHF", eref, "rows", len(al))
    if name == "fe2s2":
        ua, ca = common.counts(al, 15)
        assert ua[0] == REF and ca[0] == 34
        A, B = ua[:40], common.counts(be, 15)[0][:40]
        ed = SmallUHF(Hm, max_dense=1e12).solve(A, B)[0]
        el = SmallUHF(Hm, max_dense=0).solve(A, B)[0]
        assert abs(ed - el) < 1e-8, (ed, el)
        print("fe2s2 dense == lowmem:", ed, el)
print("all checks passed")
