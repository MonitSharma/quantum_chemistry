import numpy as np
from pyscf import gto, scf, cc, ao2mo

mol = gto.M(atom='H 0 0 0; F 0 0 1.1', basis='sto-3g')
mf = scf.RHF(mol).run()

# The real hamiltonian in MO basis
h1e_mo = mf.get_hcore()
h1e_mo = mf.mo_coeff.T @ h1e_mo @ mf.mo_coeff
eri_mo = ao2mo.kernel(mol, mf.mo_coeff)

norb = mol.nao
nelec = mol.nelec

# Now, mock the system using MO integrals as the "site" integrals
dummy_mol = gto.M()
dummy_mol.nelectron = sum(nelec)
dummy_mol.spin = nelec[0] - nelec[1]
dummy_mol.incore_anyway = True

dummy_mf = scf.RHF(dummy_mol)
dummy_mf.get_hcore = lambda *args: h1e_mo
dummy_mf.get_ovlp = lambda *args: np.eye(norb)
dummy_mf._eri = ao2mo.restore(8, eri_mo, norb)

# Force MOs to identity, but importantly set mo_energy correctly!
dummy_mf.mo_coeff = np.eye(norb)
dummy_mf.mo_occ = mf.mo_occ
dummy_mf.mo_energy = mf.mo_energy # Fock diagonal!

mycc = cc.CCSD(dummy_mf)
mycc.kernel()

print("Converged:", mycc.converged)
