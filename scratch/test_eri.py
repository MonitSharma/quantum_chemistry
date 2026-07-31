import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
mol = gto.M(atom="N 0 0 0; N 0 0 1.0977", basis="sto-3g", symmetry=True)
mf = scf.RHF(mol).run()
mc = mcscf.CASSCF(mf, 8, 8)
eri = mc.get_h2eff()
print("Shape:", getattr(eri, 'shape', 'none'), "Size:", getattr(eri, 'size', 'none'))
try:
    eri1 = ao2mo.restore(1, eri, 8)
    print("Restore 1 success, shape:", eri1.shape)
except Exception as e:
    print("Restore 1 failed:", e)
