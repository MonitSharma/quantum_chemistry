import json,time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
D=Path(__file__).resolve().parent; c=json.loads((D/'configuration.json').read_text()); fc=c['fcidump']
d=DMRGDriver(scratch=str(D/'scratch_sweep_diagnostic'),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
 d.read_fcidump(filename=fc,pg='c1',iprint=0);h=np.asarray(d.h1e);g=d.unpack_g2e(d.g2e,n_sites=int(d.n_sites));ix=np.asarray(d.orbital_reordering(h,g,method='fiedler'),dtype=int);h=h[np.ix_(ix,ix)];g=g[np.ix_(ix,ix,ix,ix)];s=[int(x) for x in d.orb_sym] if d.orb_sym is not None else None
 if s is not None:s=[s[i] for i in ix]
 d.initialize_system(n_sites=int(d.n_sites),n_elec=int(d.n_elec),spin=int(d.spin),orb_sym=s);mpo=d.get_qc_mpo(h1e=h,g2e=g,ecore=float(d.ecore),unpack_g2e=False,iprint=0);ket=d.load_mps('KET',nroots=1);e0=float(np.real(d.expectation(ket,mpo,ket,iprint=0)));d.fix_restarting_mps(ket)
 t=time.perf_counter();d.dmrg(mpo,ket,n_sweeps=1,bond_dims=[1000],noises=[0.0],thrds=[1e-9],tol=1e-8,iprint=1); elapsed=time.perf_counter()-t
 b,dw,energies=d.get_dmrg_results();a=np.asarray(energies,dtype=float);e_dmrg=float(a[-1] if a.ndim==1 else a[-1,0]);e_exp=float(np.real(d.expectation(ket,mpo,ket,iprint=0)));d.copy_mps(ket,'DIAGNOSTIC_AFTER')
 out={'loaded_mps_expectation_before':e0,'one_sweep_block2_energy':e_dmrg,'one_sweep_mps_expectation_after':e_exp,'abs_block2_vs_expectation_after':abs(e_dmrg-e_exp),'elapsed_s':elapsed,'discarded_weight':float(np.asarray(dw).ravel()[-1])}
finally:d.finalize()
(D/'sweep_checkpoint_diagnostic.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
