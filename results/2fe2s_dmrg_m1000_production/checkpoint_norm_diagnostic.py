import json
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
D=Path(__file__).resolve().parent; cfg=json.loads((D/'configuration.json').read_text())
d=DMRGDriver(scratch=str(D/'scratch_checkpoint_norm'),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
 d.read_fcidump(filename=cfg['fcidump'],pg='c1',iprint=0); h=np.asarray(d.h1e); g=d.unpack_g2e(d.g2e,n_sites=int(d.n_sites)); ix=np.asarray(d.orbital_reordering(h,g,method='fiedler'),dtype=int); h=h[np.ix_(ix,ix)];g=g[np.ix_(ix,ix,ix,ix)]; sym=[int(x) for x in d.orb_sym] if d.orb_sym is not None else None
 if sym is not None:sym=[sym[i] for i in ix]
 d.initialize_system(n_sites=int(d.n_sites),n_elec=int(d.n_elec),spin=int(d.spin),orb_sym=sym); mpo=d.get_qc_mpo(h1e=h,g2e=g,ecore=float(d.ecore),unpack_g2e=False,iprint=0); ident=d.get_identity_mpo()
 out={}
 for tag in ('KET','KET_BEST'):
  try:
   ket=d.load_mps(tag,nroots=1); norm=float(np.real(d.expectation(ket,ident,ket,iprint=0))); num=float(np.real(d.expectation(ket,mpo,ket,iprint=0))); out[tag]={'norm':norm,'hamiltonian_numerator':num,'normalized_energy':num/norm}
  except Exception as e:out[tag]={'error':repr(e)}
finally:d.finalize()
print(json.dumps(out,indent=2));(D/'checkpoint_norm_diagnostic.json').write_text(json.dumps(out,indent=2)+'\n')
