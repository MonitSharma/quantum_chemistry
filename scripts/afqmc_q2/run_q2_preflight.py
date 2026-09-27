#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def atomic(path,obj):
 p=Path(path);q=p.with_suffix(p.suffix+".tmp");q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n");q.replace(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("phase",choices=["timestep","walkers"]);ap.add_argument("--dt",type=float,help="selected timestep required for walkers phase");ap.add_argument("--root",type=Path,default=ROOT);a=ap.parse_args()
 if a.phase=="walkers" and a.dt is None: ap.error("--dt is required for walkers stage")
 stage="convergence_"+a.phase;out=a.root/"results/afqmc_q2_2fe2s";state=out/(stage+"_progress.json")
 tasks=[];seeds=[701,702,703]
 if a.phase=="timestep":
  for k in (1,100):
   for dt in (0.01,0.005,0.0025):
    steps=int(round(2.0/dt));blocks=steps//5
    for seed in seeds: tasks.append(("reoptimized_topK",k,dt,512,seed,5,blocks,max(4,blocks//5)))
 else:
  for k in (1,100):
   for walkers in (256,1024):
    steps=int(round(2.0/a.dt));blocks=steps//5
    for seed in seeds: tasks.append(("reoptimized_topK",k,a.dt,walkers,seed,5,blocks,max(4,blocks//5)))
 started=time.time();done=[]
 for idx,t in enumerate(tasks):
  fam,k,dt,nw,seed,spb,nb,discard=t
  dest=out/stage/fam/f"k{k}"/f"dt{dt:g}_w{nw}_seed{seed}"
  logfile=dest/"console.log";dest.mkdir(parents=True,exist_ok=True)
  complete=dest/"completed.json"
  if complete.exists(): done.append({"index":idx,"status":"already_complete","run":str(dest)});continue
  cmd=[str(a.root/".venv/bin/python"),"-u",str(a.root/"scripts/afqmc_q2/run_q2_calibration.py"),"--stage",stage,"--family",fam,"--k",str(k),"--dt",str(dt),"--walkers",str(nw),"--seed",str(seed),"--steps-per-block",str(spb),"--blocks",str(nb),"--discard-blocks",str(discard),"--root",str(a.root)]
  env=os.environ.copy();env["Q2_EXACT_LAUNCH"]="numactl --physcpubind=0 --membind=0 env OMP_NUM_THREADS=1 OMP_PROC_BIND=close OMP_PLACES=cores OMP_DYNAMIC=FALSE MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=1 "+" ".join(cmd)
  env["Q2_NUMACTL_BINDING"]="numactl --physcpubind=0 --membind=0"
  with logfile.open("a") as log: rc=subprocess.run(cmd,cwd=a.root,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
  status="complete" if rc==0 and complete.exists() else "failed"
  done.append({"index":idx,"status":status,"returncode":rc,"run":str(dest)})
  atomic(state,{"phase":a.phase,"stage":stage,"total_runs":len(tasks),"completed_count":sum(x["status"] in ("complete","already_complete") for x in done),"current_run":done[-1],"runs":done,"selected_dt":a.dt,"updated_unix":time.time()})
  print(json.dumps(done[-1]),flush=True)
  if status!="complete": raise SystemExit(f"run failed: {done[-1]}")
 atomic(state,{"phase":a.phase,"stage":stage,"status":"COMPLETE","total_runs":len(tasks),"completed_count":len(tasks),"runs":done,"selected_dt":a.dt,"wall_seconds":time.time()-started})
 print(json.dumps({"status":"COMPLETE","phase":a.phase,"n_runs":len(tasks),"wall_seconds":time.time()-started}),flush=True)
if __name__=="__main__":main()
