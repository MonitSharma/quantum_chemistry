from pyscf import gto, scf, mcscf
mol = gto.M(atom="N 0 0 0; N 0 0 1.0977", basis="sto-3g")
mf = scf.RHF(mol).run()
mc = mcscf.CASSCF(mf, 8, 8)
eri = mc.get_h2eff()
print(type(eri), eri.shape, eri.size)
