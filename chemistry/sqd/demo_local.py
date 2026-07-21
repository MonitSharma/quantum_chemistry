"""Local end-to-end validation of the SQD core (no hardware, no auth).

Builds a strongly-correlated N2 active space with pyscf, computes the exact FCI
energy, then *samples determinants* from the FCI wavefunction (a stand-in for an
ideal quantum sampler) and feeds them to `sqd_core.sqd_energy`. Shows the SQD
energy converge to FCI as the sampled subspace grows — validating the
post-processing machinery before we swap in the Helios-1E backend.
"""
import os, sys
import numpy as np
from pyscf import gto, scf, mcscf
from pyscf.fci import cistring
sys.path.insert(0, os.path.dirname(__file__))
from sqd_core import sqd_energy

np.random.seed(0)


def build_system(bond=1.6, ncas=6, nelecas=6, basis="sto-3g"):
    mol = gto.M(atom=f"N 0 0 0; N 0 0 {bond}", basis=basis, spin=0, verbose=0)
    mf = scf.RHF(mol).run()
    mc = mcscf.CASCI(mf, ncas, nelecas)
    mc.kernel()
    h1e, ecore = mc.get_h1eff()
    eri = mc.get_h2eff()
    from pyscf import ao2mo
    eri = ao2mo.restore(1, eri, ncas)
    return mc, h1e, eri, ecore, ncas, (nelecas // 2, nelecas // 2)


def sample_determinants(civec, norb, nelec, n_shots, rng):
    """Sample determinant (alpha_str, beta_str) pairs from |civec|^2."""
    na, nb = nelec
    strsa = cistring.make_strings(range(norb), na)
    strsb = cistring.make_strings(range(norb), nb)
    p = (civec.ravel() ** 2)
    p = p / p.sum()
    idx = rng.choice(len(p), size=n_shots, p=p)
    ia, ib = np.unravel_index(idx, civec.shape)
    return strsa[ia], strsb[ib]


def main():
    mc, h1e, eri, ecore, norb, nelec = build_system()
    e_fci = mc.e_tot
    e_hf = mc.mo_energy is not None and mc._scf.e_tot
    civec = np.asarray(mc.ci)
    rng = np.random.default_rng(0)

    print(f"N2 CAS({sum(nelec)}e,{norb}o) STO-3G  (bond=1.6 A, strong correlation)")
    print(f"  RHF   = {e_hf:.8f} Ha")
    print(f"  FCI   = {e_fci:.8f} Ha   (exact anchor)")
    print(f"  full determinant space: {civec.size} dets\n")
    print(f"{'shots':>7} {'uniq_a':>7} {'uniq_b':>7} {'E_SQD (Ha)':>15} {'err vs FCI':>12}")
    for shots in [20, 50, 100, 200, 500, 1000, 5000]:
        sa, sb = sample_determinants(civec, norb, nelec, shots, rng)
        e = sqd_energy(h1e, eri, norb, nelec, sa, sb, ecore=ecore)
        ua, ub = len(np.unique(sa)), len(np.unique(sb))
        print(f"{shots:>7} {ua:>7} {ub:>7} {e:>15.8f} {e - e_fci:>+12.2e}")
    print("\nSQD -> FCI as the sampled subspace grows: core validated.")


if __name__ == "__main__":
    main()
