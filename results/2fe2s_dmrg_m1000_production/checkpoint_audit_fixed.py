import hashlib,json,time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
D=Path(__file__).resolve().parent; cfg=json.loads((D/'configuration.json').read_text()); saved=json.loads((D/'result.json').read_text())
fc=Path(cfg['fcidump']); digest=hashlib.sha256(fc.read_bytes()).hexdigest()
drv=DMRGDriver(scratch=str(D/'scratch_checkpoint_audit_fixed'),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
 drv.read_fcidump(filename=str(fc),pg='c1',iprint=0); h=np.asarray(drv.h1e); g=drv.unpack_g2e(drv.g2e,n_sites=int(drv.n_sites)); ix=np.asarray(drv.orbital_reordering(h,g,method='fiedler'),dtype=int)
 if digest!=cfg['fcidump_sha256'] or ix.tolist()!=cfg['ordering_indices']: raise RuntimeError('Hamiltonian or ordering mismatch')
 h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]; sym=[int(x) for x in drv.orb_sym] if drv.orb_sym is not None else None
 if sym is not None: sym=[sym[i] for i in ix]
 drv.initialize_system(n_sites=int(drv.n_sites),n_elec=int(drv.n_elec),spin=int(drv.spin),orb_sym=sym); mpo=drv.get_qc_mpo(h1e=h,g2e=g,ecore=float(drv.ecore),unpack_g2e=False,iprint=0)
 ket=drv.load_mps('KET',nroots=1); before=float(np.real(drv.expectation(ket,mpo,ket,iprint=0))); drv.fix_restarting_mps(ket); after=float(np.real(drv.expectation(ket,mpo,ket,iprint=0)))
finally: drv.finalize()
prod=float(saved['persisted_checkpoint_energy']); out={'recorded_checkpoint_energy':prod,'loaded_energy_before_fix':before,'replay_energy_after_fix':after,'absolute_difference':abs(after-prod),'tolerance_eh':1e-8,'passed':abs(after-prod)<=1e-8,'hamiltonian_sha256':digest,'ordering_indices':ix.tolist(),'mps_source':str(D/'scratch_checkpoint_audit_fixed')+'::KET','fix_restarting_mps_applied':True,'verified_unix':time.time()}
(D/'checkpoint_replay_fixed_audit.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
