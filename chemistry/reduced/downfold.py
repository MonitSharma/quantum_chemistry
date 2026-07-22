"""Frozen-core downfolding of a large FCIDUMP into nested reduced active spaces.

Iron-sulfur clusters are multireference, so full-system RHF does not converge on
the 36-orbital 4Fe-4S FCIDUMP. We therefore downfold the *integrals directly*:
choose a frontier window of `ncas` orbitals (aufbau filling — first (nelec-nelecas)/2
frozen doubly occupied, the rest frozen empty) and fold the frozen core into an
effective 1-body operator + constant. The resulting small active-space Hamiltonian
*does* support RHF/CCSD/FCI, giving a valid reduced model + CCSD seed + exact
reference for the tuning driver. Everything is kept in one (active-RHF) orbital
basis so the SQD integrals and the LUCJ CCSD amplitudes are consistent.

Nested sizes for 4Fe-4S: ncas = 8 / 12 / 14 / 16 orbitals = 16 / 24 / 28 / 32 qubits.
"""
from __future__ import annotations
import numpy as np
from pyscf import gto, scf, ao2mo, cc, fci
from pyscf.tools import fcidump


def frozen_core_downfold(h1, h2full, ecore, nelec, ncas, nelecas):
    """Manual frozen-core transformation (chemist notation (pq|rs)=h2full[p,q,r,s])."""
    ncore = (nelec - nelecas) // 2
    c = slice(0, ncore)
    a = slice(ncore, ncore + ncas)
    e_fc = (2.0 * np.einsum("ii->", h1[c, c])
            + 2.0 * np.einsum("iijj->", h2full[c, c, c, c])
            - np.einsum("ijji->", h2full[c, c, c, c]))
    h1e = (h1[a, a]
           + 2.0 * np.einsum("pqii->pq", h2full[a, a, c, c])
           - np.einsum("piiq->pq", h2full[a, c, c, a]))
    h2e = np.ascontiguousarray(h2full[a, a, a, a])
    return h1e, h2e, float(ecore + e_fc), ncore


def _fake_mf(h1e, h2e, ncas, nelecas):
    """RHF on a custom active-space Hamiltonian (small -> converges)."""
    mol = gto.M(verbose=0)
    mol.nelectron = nelecas
    mol.incore_anyway = True
    mf = scf.RHF(mol)
    mf.get_hcore = lambda *a: h1e
    mf.get_ovlp = lambda *a: np.eye(ncas)
    mf._eri = ao2mo.restore(8, h2e, ncas)
    mf.energy_nuc = lambda *a: 0.0
    mf.max_cycle = 200
    mf.kernel()
    return mf


def downfold_fcidump(path, ncas, nelecas):
    d = fcidump.read(path)
    h1 = np.asarray(d["H1"]); norb = int(d["NORB"]); nelec = int(d["NELEC"])
    h2full = ao2mo.restore(1, np.asarray(d["H2"]), norb)
    h1e, h2e, ecore_eff, ncore = frozen_core_downfold(h1, h2full, d["ECORE"],
                                                       nelec, ncas, nelecas)
    mf = _fake_mf(h1e, h2e, ncas, nelecas)
    C = mf.mo_coeff
    # integrals in the active-RHF MO basis (pyscf convention) for SQD + CCSD
    h1_mo = C.T @ h1e @ C
    eri_mo = ao2mo.restore(1, ao2mo.kernel(mf._eri, C), ncas)
    mycc = cc.CCSD(mf); mycc.kernel()
    e_fci, _ = fci.FCI(mf).kernel()
    na = nelecas // 2
    return dict(h1e=h1_mo, eri=eri_mo, ecore=ecore_eff, norb=ncas, nelec=(na, na),
                e_fci=float(e_fci + ecore_eff), e_hf=float(mf.e_tot + ecore_eff),
                e_ccsd=float(mycc.e_tot + ecore_eff), t1=mycc.t1, t2=mycc.t2,
                ncore=ncore, source=path)


if __name__ == "__main__":
    import argparse, os
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", required=True)
    ap.add_argument("--ncas", type=int, default=8)
    ap.add_argument("--nelecas", type=int, default=8)
    ap.add_argument("--save", default=None, help="optional .npz of the reduced Hamiltonian")
    a = ap.parse_args()
    s = downfold_fcidump(a.fcidump, a.ncas, a.nelecas)
    print(f"downfold {os.path.basename(a.fcidump)} -> CAS({sum(s['nelec'])}e,{s['norb']}o) "
          f"= {2*s['norb']} qubits  (ncore={s['ncore']})")
    print(f"  ecore={s['ecore']:.6f}  HF={s['e_hf']:.6f}  CCSD={s['e_ccsd']:.6f}  FCI={s['e_fci']:.6f}")
    if a.save:
        np.savez(a.save, **{k: v for k, v in s.items() if v is not None})
        print("  saved", a.save)
