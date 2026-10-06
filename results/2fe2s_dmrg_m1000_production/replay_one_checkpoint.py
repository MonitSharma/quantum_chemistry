#!/usr/bin/env python3
import hashlib,json,sys,time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
D=Path(__file__).resolve().parent
if len(sys.argv)!=5: raise SystemExit('usage: replay_one_checkpoint.py scratch tag expected_energy output_json')
scratch=Path(sys.argv[1]); tag=sys.argv[2]; expected=float(sys.argv[3]); out=Path(sys.argv[4])
cfg=json.loads((D/'configuration.json').read_text()); fc=Path(cfg['fcidump']); digest=hashlib.sha256(fc.read_bytes()).hexdigest()
if digest!=cfg['fcidump_sha256'] or digest!='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7': raise SystemExit('canonical FCIDUMP hash mismatch')
if not scratch.is_dir(): raise SystemExit('replay clone missing')
drv=DMRGDriver(scratch=str(scratch),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
    drv.read_fcidump(filename=str(fc),pg='c1',iprint=0)
    h=np.asarray(drv.h1e); g=drv.unpack_g2e(drv.g2e,n_sites=int(drv.n_sites))
    ix=np.asarray(drv.orbital_reordering(h,g,method='fiedler'),dtype=int)
    if ix.tolist()!=cfg['ordering_indices']: raise RuntimeError('Fiedler ordering differs from canonical configuration')
    if int(drv.n_sites)!=20 or int(drv.n_elec)!=30 or int(drv.spin)!=0: raise RuntimeError('system electron/orbital/spin mismatch')
    h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
    sym=[int(x) for x in drv.orb_sym] if drv.orb_sym is not None else None
    if sym is not None: sym=[sym[i] for i in ix]
    drv.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=sym)
    mpo=drv.get_qc_mpo(h1e=h,g2e=g,ecore=float(drv.ecore),unpack_g2e=False,iprint=0)
    identity=drv.get_identity_mpo()
    ket=drv.load_mps(tag,nroots=1); drv.fix_restarting_mps(ket)
    norm=float(np.real(drv.expectation(ket,identity,ket,iprint=0)))
    numerator=float(np.real(drv.expectation(ket,mpo,ket,iprint=0)))
    energy=numerator/norm
finally: drv.finalize()
diff=abs(energy-expected)
record={'checkpoint':tag,'recorded_energy_eh':expected,'hamiltonian_numerator_eh':numerator,
 'replayed_energy_eh':energy,'absolute_difference_eh':diff,'norm':norm,'passed':diff<=1e-8,
 'tolerance_eh':1e-8,'fcidump_sha256':digest,'ordering_indices':ix.tolist(),
 'scratch_clone':str(scratch),'verified_unix':time.time(),'fresh_process':True,
 'normalization':'energy=numerator/norm using identity-MPO norm'}
out.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record),flush=True)
if not record['passed']: raise SystemExit('replayed direct MPS expectation outside 1e-8 Eh')
