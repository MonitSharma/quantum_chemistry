import numpy as np
from pyscf import gto, scf, cc, ao2mo

norb = 4
nelec = (2, 2)
h1e = np.random.rand(norb, norb)
h1e = h1e + h1e.T
eri = np.random.rand(norb, norb, norb, norb)
# symmetrize eri
eri = eri + eri.transpose(1,0,2,3)
eri = eri + eri.transpose(0,1,3,2)
eri = eri + eri.transpose(2,3,0,1)

mol = gto.M()
mol.nelectron = sum(nelec)
mol.spin = nelec[0] - nelec[1]
mol.incore_anyway = True

mf = scf.RHF(mol)
mf.get_hcore = lambda *args: h1e
mf.get_ovlp = lambda *args: np.eye(norb)
mf._eri = ao2mo.restore(8, eri, norb)

mf.kernel()
mycc = cc.CCSD(mf)
mycc.kernel()

print("Converged:", mycc.converged)
print("T1 shape:", getattr(mycc.t1, 'shape', 'tuple'))
