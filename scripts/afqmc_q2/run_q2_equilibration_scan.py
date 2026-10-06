#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def atomic(p,x):
 p=Path(p);t=p.with_suffix(p.suffix+".tmp");t.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n");t.replace(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--dt",type=float,required=True);ap.add_argument("--walkers",type=int,default=64);ap.add_argument("--steps",type=int,default=2000);ap.add_argument("--cpu",type=int,default=0);ap.add_argument("--numa",type=int,default=0);ap.add_argument("--root",type=Path,default=ROOT);a=ap.parse_args()
 if a.steps%5:ap.error("--steps must be divisible by 5")
 stage=f"equilibration_tau{int(a.steps*a.dt)}";out=a.root/"results/afqmc_q2_2fe2s";state=out/(stage+"_progress.json");tasks=[]
 for k in (1,100):
  for seed in (801,802,803):tasks.append((k,seed))
 done=[];t0=time.time()
 for i,(k,seed) in enumerate(tasks):
  dest=out/stage/"reoptimized_topK"/f"k{k}"/f"dt{a.dt:g}_w{a.walkers}_seed{seed}";dest.mkdir(parents=True,exist_ok=True)
  complete=dest/"completed.json"
  if complete.exists():done.append({"index":i,"status":"already_complete","path":str(dest)});continue
  cmd=[str(a.root/".venv/bin/python"),"-u",str(a.root/"scripts/afqmc_q2/run_q2_calibration.py"),"--stage",stage,"--family","reoptimized_topK","--k",str(k),"--dt",str(a.dt),"--walkers",str(a.walkers),"--seed",str(seed),"--steps-per-block","5","--blocks",str(a.steps//5),"--discard-blocks","0","--root",str(a.root)]
  env=os.environ.copy();env.update({"Q2_EXACT_LAUNCH":f"numactl --physcpubind={a.cpu} --membind={a.numa} env OMP_NUM_THREADS=1 OMP_PROC_BIND=close OMP_PLACES=cores OMP_DYNAMIC=FALSE MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=1 "+" ".join(cmd),"Q2_NUMACTL_BINDING":f"numactl --physcpubind={a.cpu} --membind={a.numa}"})
  with (dest/"console.log").open("a") as f:rc=subprocess.run(cmd,cwd=a.root,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
  item={"index":i,"status":"complete" if rc==0 and complete.exists() else "failed","returncode":rc,"path":str(dest)};done.append(item)
  atomic(state,{"status":"RUNNING","stage":stage,"completed_count":sum(x["status"] in ("complete","already_complete") for x in done),"total_runs":len(tasks),"current_run":item,"runs":done,"dt":a.dt,"walkers":a.walkers,"steps_per_run":a.steps})
  print(json.dumps(item),flush=True)
  if item["status"]!="complete":raise SystemExit(1)
 atomic(state,{"status":"COMPLETE","stage":stage,"completed_count":len(tasks),"total_runs":len(tasks),"runs":done,"dt":a.dt,"walkers":a.walkers,"steps_per_run":a.steps,"wall_seconds":time.time()-t0})
 print(json.dumps({"status":"COMPLETE","stage":stage,"wall_seconds":time.time()-t0}),flush=True)
if __name__=="__main__":main()
