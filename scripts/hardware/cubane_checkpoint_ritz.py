"""Mixed singlet matrix elements against a private copy of the certified M=3000 state."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT=Path("/home/hclau/quantum_chemistry_main")
sys.path.insert(0,str(ROOT/"scripts/server"))
from fe4s4_dmrg_worker import load_rotated, make_driver, sha256

run=Path(__file__).resolve().parent
src=Path("/home/hclau/swarm_runs/fe4s4/helios_frag4_12_34_m3000_polish_v2")
trial=json.loads((run/"cubane_trial.json").read_text())
progress=json.loads((src/"progress.json").read_text())
replay=json.loads((src/"replay_M3000.json").read_text())
order=trial["order"]
rot=src/"fe4s4_localized.fcidump"
assert order==progress["order"] and sha256(str(rot))==trial["rotated_sha256"]==replay["rotated_sha256"]
assert abs(replay["norm"]-1)<1e-12
scratch=run/"scratch"
scratch.mkdir(exist_ok=True)
for glob in ["KET-mps_info.bin","F.MPS.KET.*","F.MPS.INFO.KET.*"]:
    for fp in (src/"scratch").glob(glob):
        shutil.copy2(fp,scratch/fp.name)
driver=make_driver(str(run),2,8)
ket=driver.load_mps(tag="KET")
assert ket.info.bond_dim==3000
h,g,ecore=load_rotated(str(rot))
energy=replay["replay_energy"]
shifted=driver.get_qc_mpo(h1e=h[np.ix_(order,order)],g2e=g[np.ix_(order,order,order,order)],
                          ecore=ecore-energy,iprint=0)
eye=driver.get_identity_mpo()
u=driver.get_mps_from_csf_coefficients(trial["csfs"],np.array(trial["coef_site"]),tag="HWCSF",dot=1,iprint=0)
def ex(a,m,b):
    return float(driver.expectation(a,m,b,iprint=0))
norm=ex(u,eye,u)
assert abs(norm-1)<1e-10
shift_u=ex(u,shifted,u)
print("trial energy and target",energy+shift_u,trial["target_energy"],flush=True)
assert abs(energy+shift_u-trial["target_energy"])<1e-8
s=ex(u,eye,ket)/np.sqrt(replay["norm"])
r=ex(u,shifted,ket)/np.sqrt(replay["norm"])
r_reverse=ex(ket,shifted,u)/np.sqrt(replay["norm"])
assert abs(r-r_reverse)<1e-9
orth=1-s*s
assert orth>1e-7
values,vectors=np.linalg.eigh([[0,r/np.sqrt(orth)],[r/np.sqrt(orth),(shift_u-2*s*r)/orth]])
v=vectors[:,0]
coeff=[float(v[0]-s*v[1]/np.sqrt(orth)),float(v[1]/np.sqrt(orth))]
result=dict(reference_eh=energy,trial_eh=energy+shift_u,overlap=s,shifted_cross_eh=r,
            reverse_cross_eh=r_reverse,lowering_eh=-values[0],ritz_eh=energy+values[0],
            normalized_reference_and_trial_coefficients=coeff,trial_norm=norm,
            exceeds_replay_tolerance=bool(-values[0]>1e-8),rotated_sha256=trial["rotated_sha256"])
(run/"checkpoint_ritz.json").write_text(json.dumps(result,indent=2))
print(result,flush=True)
