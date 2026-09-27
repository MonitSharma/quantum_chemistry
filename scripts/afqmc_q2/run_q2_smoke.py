#!/usr/bin/env python3
from __future__ import annotations
import json,os,sys,time,hashlib,resource
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from chemistry.fulqrum_bridge.bridge import load_frozen_problem
from chemistry.afqmc_bridge.hamiltonian import make_ipie_hamiltonian
from chemistry.afqmc_bridge.trials import make_particle_hole_trial
from ipie.qmc.afqmc import AFQMC
from ipie.utils.mpi import MPIHandler

def main():
 out=ROOT/"results/afqmc_q2_2fe2s/smoke";out.mkdir(parents=True,exist_ok=True)
 done=out/"completed.json"
 if done.exists(): print(done.read_text());return
 p=load_frozen_problem(ROOT);system,ham,chol,fac=make_ipie_hamiltonian(p)
 x=json.loads((ROOT/"results/afqmc_q2_2fe2s/inputs/trial_reoptimized_topK_k1.json").read_text())
 from chemistry.budget_sqd.determinants import Determinant
 ds=[Determinant(int(d["alpha"]),int(d["beta"])) for d in x["determinants"]]
 trial,loaded=make_particle_hole_trial(ds,x["coefficients"],p.norb,p.nelec,1)
 mpi=MPIHandler(verbose=False);trial.half_rotate(ham,mpi.scomm)
 afqmc=AFQMC.build(num_elec=p.nelec,hamiltonian=ham,trial_wavefunction=trial,num_walkers=16,seed=178321,
  num_steps_per_block=1,num_blocks=10,timestep=0.005,stabilize_freq=1,pop_control_freq=1,verbose=False,mpi_handler=mpi)
 est=out/"estimators.h5";t=time.time();afqmc.run(estimator_filename=str(est),verbose=False)
 import h5py
 with h5py.File(est,"r") as f:
  keys=list(f.keys());meta={k:{"shape":list(f[k].shape) if hasattr(f[k],"shape") else None,"dtype":str(f[k].dtype) if hasattr(f[k],"dtype") else None} for k in keys}
  numeric=[]
  def visit(name,obj):
   if isinstance(obj,h5py.Dataset) and obj.dtype.kind in "fci": numeric.extend(np.asarray(obj).ravel().tolist())
  f.visititems(visit)
 finite=bool(np.all(np.isfinite(np.asarray(numeric))))
 if not est.exists() or not finite: raise RuntimeError("AFQMC smoke estimator missing or non-finite")
 info={"status":"PASS","ipie_version":__import__("importlib.metadata",fromlist=["version"]).version("ipie"),"seed":178321,"trial_family":"reoptimized_topK","K":1,"loaded_trial":loaded,"dt":0.005,"walkers":16,"nsteps_per_block":1,"nblocks":10,"total_steps":10,"estimator_file":str(est.relative_to(ROOT)),"estimator_file_sha256":hashlib.sha256(est.read_bytes()).hexdigest(),"hdf5_keys":meta,"all_numeric_estimators_finite":finite,"wall_seconds":time.time()-t,"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"numa_cpu_set":sorted(os.sched_getaffinity(0)),"numa_binding":"numactl --cpunodebind=0 --membind=0","command":"numactl --cpunodebind=0 --membind=0 env OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=18 .venv/bin/python -u scripts/afqmc_q2/run_q2_smoke.py","environment":{"OMP_NUM_THREADS":"18","OMP_PROC_BIND":"close","OMP_PLACES":"cores","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","NUMBA_NUM_THREADS":"18"},"native_restart_support":"disabled by ipie 0.7.1 AFQMC driver; resume is at complete run-unit boundary"}
 done.write_text(json.dumps(info,indent=2,sort_keys=True)+"\n");print(json.dumps(info,indent=2),flush=True)
if __name__=="__main__":main()
