#!/usr/bin/env python3
from __future__ import annotations
import argparse,hashlib,importlib.metadata,json,os,resource,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from chemistry.fulqrum_bridge.bridge import load_frozen_problem
from chemistry.afqmc_bridge.hamiltonian import make_ipie_hamiltonian
from chemistry.afqmc_bridge.trials import make_particle_hole_trial
from chemistry.afqmc_bridge.analysis import parse_ipie_estimates,blocking_summary
from ipie.qmc.afqmc import AFQMC
from ipie.utils.mpi import MPIHandler
from chemistry.budget_sqd.determinants import Determinant

def atomic_json(path,obj):
 p=Path(path);tmp=p.with_suffix(p.suffix+".tmp");tmp.parent.mkdir(parents=True,exist_ok=True);tmp.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=True)+"\n");tmp.replace(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--family",choices=["reoptimized_topK","truncated_parent"],required=True);ap.add_argument("--k",type=int,required=True);ap.add_argument("--dt",type=float,required=True);ap.add_argument("--walkers",type=int,required=True);ap.add_argument("--seed",type=int,required=True);ap.add_argument("--steps-per-block",type=int,default=5);ap.add_argument("--blocks",type=int,default=100);ap.add_argument("--discard-blocks",type=int,default=20);ap.add_argument("--stage",default="preflight");ap.add_argument("--root",type=Path,default=ROOT);a=ap.parse_args()
 key=f"{a.stage}/{a.family}/k{a.k}/dt{a.dt:g}/w{a.walkers}/seed{a.seed}"
 out=a.root/"results/afqmc_q2_2fe2s"/a.stage/a.family/f"k{a.k}"/f"dt{a.dt:g}_w{a.walkers}_seed{a.seed}";out.mkdir(parents=True,exist_ok=True)
 complete=out/"completed.json"
 if complete.exists(): print("SKIP_ALREADY_COMPLETE",complete);return
 lock=out/"running.pid"
 try:
  fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o644);os.write(fd,str(os.getpid()).encode());os.close(fd)
 except FileExistsError:
  try: pid=int(lock.read_text())
  except Exception: pid=-1
  if pid>0:
   try: os.kill(pid,0);print("SKIP_ACTIVE",pid);return
   except ProcessLookupError: pass
  lock.unlink(missing_ok=True);fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o644);os.write(fd,str(os.getpid()).encode());os.close(fd)
 t0=time.time()
 try:
  p=load_frozen_problem(a.root);system,ham,chol,fac=make_ipie_hamiltonian(p)
  trial_path=a.root/"results/afqmc_q2_2fe2s/inputs"/f"trial_{a.family}_k{a.k}.json";x=json.loads(trial_path.read_text())
  if x["hamiltonian_sha256"]!=p.hamiltonian_sha256: raise RuntimeError("trial Hamiltonian hash mismatch")
  ds=[Determinant(int(d["alpha"]),int(d["beta"])) for d in x["determinants"]]
  trial,loaded=make_particle_hole_trial(ds,x["coefficients"],p.norb,p.nelec,a.k)
  mpi=MPIHandler(verbose=False);trial.half_rotate(ham,mpi.scomm)
  afqmc=AFQMC.build(num_elec=p.nelec,hamiltonian=ham,trial_wavefunction=trial,num_walkers=a.walkers,seed=a.seed,
    num_steps_per_block=a.steps_per_block,num_blocks=a.blocks,timestep=a.dt,stabilize_freq=5,pop_control_freq=5,verbose=False,mpi_handler=mpi)
  est=out/"estimators.h5";interrupted=[]
  if est.exists():
   partial=out/f"estimators_interrupted_{int(time.time())}.h5";est.replace(partial);interrupted.append(str(partial.relative_to(a.root)))
  afqmc.run(estimator_filename=str(est),verbose=False)
  records=parse_ipie_estimates(est);energies=[v for group in records for v in group["energy_Eh"]]
  stat=blocking_summary(energies,discard_blocks=a.discard_blocks)
  if len(energies)<=a.discard_blocks: raise RuntimeError("run has no post-equilibration samples")
  env_names=["OMP_NUM_THREADS","OMP_PROC_BIND","OMP_PLACES","OMP_DYNAMIC","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","NUMBA_NUM_THREADS"]
  result={"status":"COMPLETE","run_key":key,"family":a.family,"K":a.k,"requested_ndets":a.k,"actual_ndets":loaded["actual_ndets"],"ndets_trial_observables":loaded["ndets_trial_observables"],"ndets_density_mean_field":loaded["ndets_density_mean_field"],"num_det_chunks":loaded["num_det_chunks"],"support_sha256":loaded["support_sha256"],"dt":a.dt,"walkers_total":a.walkers*mpi.comm.size,"walkers_per_rank":a.walkers,"mpi_ranks":mpi.comm.size,"seed":a.seed,"steps_per_block":a.steps_per_block,"num_blocks":a.blocks,"total_steps":a.steps_per_block*a.blocks,"equilibration_discarded_blocks":a.discard_blocks,"energy_series_Eh":energies,"blocking":stat,"estimator_files":[str(est.relative_to(a.root))],"estimator_sha256":hashlib.sha256(est.read_bytes()).hexdigest(),"interrupted_partial_estimator_files":interrupted,"factorization":fac,"Hamiltonian_sha256":p.hamiltonian_sha256,"wall_seconds":time.time()-t0,"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"cpu_affinity":sorted(os.sched_getaffinity(0)),"numa_binding":os.environ.get("Q2_NUMACTL_BINDING","numactl --physcpubind=0 --membind=0"),"env":{n:os.environ.get(n) for n in env_names},"ipie_version":importlib.metadata.version("ipie"),"native_checkpoint":"unavailable in ipie AFQMC driver; unit restarts at family/K/dt/walker/seed boundary","command":os.environ.get("Q2_EXACT_LAUNCH",sys.executable+" -u "+" ".join(sys.argv))}
  atomic_json(complete,result);print(json.dumps({k:result[k] for k in ["status","run_key","wall_seconds","peak_rss_bytes","blocking"]},indent=2),flush=True)
 finally:
  lock.unlink(missing_ok=True)
if __name__=="__main__":main()
