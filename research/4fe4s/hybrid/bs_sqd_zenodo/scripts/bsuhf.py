"""Broken-symmetry UHF from an FCIDUMP (own implementation of the recipe in arXiv:2611.04496 App. A).

Fragment AF guess (orbital-diagonal, full polarization) -> UHF -> internal+external
stability following with Newton. Writes canonical BS-UHF MO coefficients (in the FCIDUMP basis).

usage: python -I bsuhf.py FCIDUMP GROUPS_JSON OUT.npz [MO_BASIS.npy]
GROUPS_JSON: {"frag": [orbitals...], ..., "up": [...], "down": [...]}
MO_BASIS.npy (optional): orthogonal matrix L whose columns define the orbitals the
fragment indices refer to (e.g. localized orbitals); the guess is built in that basis.
"""
import json
import sys
import time

import numpy as np
from pyscf import gto, scf, tools, ao2mo


def build_uhf(fcidump):
    c = tools.fcidump.read(fcidump)
    n, ne, ms2 = c["NORB"], c["NELEC"], c.get("MS2", 0)
    mol = gto.M(verbose=0)
    mol.nelectron = ne
    mol.spin = ms2
    mol.incore_anyway = True
    mol.nao_nr = lambda *a: n
    mol.energy_nuc = lambda *a: c["ECORE"]
    m = scf.UHF(mol)
    h1 = c["H1"]
    m.get_hcore = lambda *a: h1
    m.get_ovlp = lambda *a: np.eye(n)
    m._eri = ao2mo.restore(8, c["H2"], n)
    m.max_cycle = 400
    m.conv_tol = 1e-10
    return m, n, ((ne + ms2) // 2, (ne - ms2) // 2)


def guess(n, groups, L=None):
    up, down = set(groups["up"]), set(groups["down"])
    da, db = np.zeros(n), np.zeros(n)
    for name, orbs in groups.items():
        if name in ("up", "down", "pol"):
            continue
        for x in orbs:
            if name in up:
                da[x], db[x] = 1.0, 0.0
            elif name in down:
                da[x], db[x] = 0.0, 1.0
            else:
                da[x], db[x] = 1.0, 1.0
    Da, Db = np.diag(da), np.diag(db)
    if L is not None:
        Da, Db = L @ Da @ L.T, L @ Db @ L.T
    return Da, Db


def follow(m, n_iter=12):
    best = m
    for _ in range(n_iter):
        res = m.stability(return_status=True, external=True)
        mo, si, se = res[0], res[-2], res[-1]
        try:
            m = m.newton().run(mo if isinstance(mo, tuple) else m.mo_coeff)
        except Exception as exc:  # noqa: BLE001
            print("newton failed", exc)
            break
        if m.e_tot < best.e_tot:
            best = m
        if si and se:
            break
    return best


def main():
    fcidump, groups_json, out = sys.argv[1:4]
    L = np.load(sys.argv[4]) if len(sys.argv) > 4 else None
    groups = json.loads(open(groups_json).read())
    t = time.time()
    m, n, nelec = build_uhf(fcidump)
    Da, Db = guess(n, groups, L)
    m.kernel(dm0=(Da, Db))
    print("SCF", m.e_tot, m.spin_square()[0], flush=True)
    m = follow(m)
    s2 = m.spin_square()[0]
    print("BSUHF E", repr(m.e_tot), "S2", round(s2, 6), "nelec", nelec, "t", round(time.time() - t, 1))
    np.savez(out, mo_a=m.mo_coeff[0], mo_b=m.mo_coeff[1], ea=m.mo_energy[0], eb=m.mo_energy[1],
             occ_a=m.mo_occ[0], occ_b=m.mo_occ[1], e=m.e_tot, s2=s2)


if __name__ == "__main__":
    main()
