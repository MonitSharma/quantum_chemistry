#!/usr/bin/env python3
from __future__ import annotations
import argparse,csv,json,math
import numpy as np
from collections import defaultdict
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from chemistry.afqmc_bridge.analysis import combine_seed_summaries

def read_records(base):
    paths=list(base.rglob("completed.json"));groups=defaultdict(list);records=[]
    for path in paths:
        x=json.loads(path.read_text())
        if x.get("status")!="COMPLETE":continue
        key=(x["family"],x["K"],x["dt"],x["walkers_total"])
        groups[key].append(x);records.append(x)
    return groups,records

def analyze_timestep(root):
    base=root/"results/afqmc_q2_2fe2s/convergence_timestep";groups,records=read_records(base)
    entries=[]
    for (family,k,dt,nw),runs in sorted(groups.items()):
        if len(runs)<3:continue
        combo=combine_seed_summaries([r["blocking"] for r in runs])
        drift=[]
        for r in runs:
            e=np.asarray(r["energy_series_Eh"],dtype=float)[1:]
            e=e[int(r["equilibration_discarded_blocks"]):]
            n=max(1,len(e)//3); early=e[:n];late=e[-n:]
            d=abs(float(np.mean(late)-np.mean(early)))
            se=math.sqrt(float(np.var(early,ddof=1)/len(early)+np.var(late,ddof=1)/len(late))) if min(len(early),len(late))>1 else float("inf")
            limit=max(0.0005,2*se)
            drift.append({"seed":r["seed"],"early_mean_Eh":float(np.mean(early)),"late_mean_Eh":float(np.mean(late)),"abs_drift_Eh":d,"drift_limit_Eh":limit,"plateau":d<=limit})
        entries.append({"family":family,"K":k,"dt":dt,"walkers":nw,**combo,"seeds":[r["seed"] for r in runs],"wall_seconds_sum":sum(r["wall_seconds"] for r in runs),"equilibration_drift":drift,"equilibrated_all_seeds":all(x["plateau"] for x in drift)})
    out=root/"results/afqmc_q2_2fe2s/convergence/timestep_summary.json";out.parent.mkdir(parents=True,exist_ok=True)
    by={(x["family"],x["K"],x["dt"]):x for x in entries};finest=0.0025;tests=[]
    for family in ("reoptimized_topK",):
      for k in (1,100):
       ref=by.get((family,k,finest))
       if not ref:continue
       for dt in (0.01,0.005):
        x=by.get((family,k,dt))
        if not x:continue
        diff=abs(x["mean_Eh"]-ref["mean_Eh"]);limit=max(0.0005,2*math.hypot(x["combined_se_Eh"],ref["combined_se_Eh"]))
        tests.append({"family":family,"K":k,"dt":dt,"reference_dt":finest,"absolute_mean_difference_Eh":diff,"acceptance_limit_Eh":limit,"consistent":diff<=limit})
    eligible=[]
    for dt in (0.01,0.005,0.0025):
      req=[x for x in tests if x["dt"]==dt]
      plateau=all(by.get(("reoptimized_topK",k,dt),{}).get("equilibrated_all_seeds",False) for k in (1,100))
      if plateau and (dt==finest or len(req)==2 and all(x["consistent"] for x in req)):eligible.append(dt)
    decision={"status":"EQUILIBRATED_AND_STABLE" if eligible else "NO_EQUILIBRATED_DT_YET","coarsest_dt_meeting_internal_consistency":max(eligible) if eligible else None,"criteria":"both K=1 and K=100 must show within-run early/late drift <= max(0.5 mEh, 2 SE), and agree with dt=0.0025 within max(0.5 mEh, 2 combined SE); choose largest passing dt; no E_ref accessed","tests":tests}
    doc={"phase":"timestep","complete_runs":len(records),"summaries":entries,"decision":decision}
    out.write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n")
    if entries:
      with out.with_suffix(".csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=[k for k in entries[0] if k!="seed_means_Eh" and k!="seed_se_Eh"],lineterminator="\n");w.writeheader();w.writerows([{k:v for k,v in x.items() if k in w.fieldnames} for x in entries])
    print(json.dumps({"runs":len(records),"summary":str(out),"decision":decision},indent=2))

def walker_stability_decision(tests):
    required={(1,256,512),(100,256,512),(1,512,1024),(100,512,1024)}
    observed={(int(x["K"]),int(x["walkers_low"]),int(x["walkers_high"])) for x in tests}
    complete=required.issubset(observed)
    eligible=[]
    for nw in (256,512,1024):
        req=[x for x in tests if x["walkers_low"]==nw or x["walkers_high"]==nw]
        if complete and req and all(x["consistent"] for x in req):
            eligible.append(nw)
    return {"status":"WALKER_STABLE" if eligible else "NO_WALKER_COUNT_MEETS_NEIGHBOR_STABILITY",
            "minimum_walker_count_meeting_neighbor_stability":min(eligible) if eligible else None,
            "criteria":"both K=1 and K=100 neighbor energies agree within max(0.5 mEh, 2 combined SE); choose smallest stable population only after all four adjacent comparisons are available; no E_ref accessed",
            "tests":tests}


def analyze_walkers(root,dt):
    outroot=root/"results/afqmc_q2_2fe2s";sources=[outroot/"convergence_walkers"]
    groups,records=read_records(sources[0]);
    # Add 512 walker records from the selected timestep stage (same dt and run length).
    tbase=outroot/"convergence_timestep";tg,tr=read_records(tbase)
    for r in tr:
        if abs(float(r["dt"])-dt)<1e-12 and int(r["walkers_total"])==512:
            groups[(r["family"],r["K"],r["dt"],r["walkers_total"])].append(r);records.append(r)
    entries=[]
    for (family,k,rdt,nw),runs in sorted(groups.items()):
        if abs(float(rdt)-dt)>1e-12 or len(runs)<3:continue
        combo=combine_seed_summaries([r["blocking"] for r in runs]);entries.append({"family":family,"K":k,"dt":rdt,"walkers":nw,**combo,"seeds":[r["seed"] for r in runs],"wall_seconds_sum":sum(r["wall_seconds"] for r in runs)})
    by={(x["family"],x["K"],x["walkers"]):x for x in entries};tests=[]
    for family in ("reoptimized_topK",):
      for k in (1,100):
       for low,high in ((256,512),(512,1024)):
        a=by.get((family,k,low));b=by.get((family,k,high))
        if a and b:
          diff=abs(a["mean_Eh"]-b["mean_Eh"]);limit=max(0.0005,2*math.hypot(a["combined_se_Eh"],b["combined_se_Eh"]))
          tests.append({"family":family,"K":k,"walkers_low":low,"walkers_high":high,"absolute_mean_difference_Eh":diff,"acceptance_limit_Eh":limit,"consistent":diff<=limit})
    decision=walker_stability_decision(tests)
    path=outroot/"convergence/walker_summary.json";path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps({"phase":"walkers","complete_runs":len(records),"summaries":entries,"decision":decision},indent=2,sort_keys=True)+"\n")
    print(json.dumps({"runs":len(records),"summary":str(path),"decision":decision},indent=2))

def main():
    p=argparse.ArgumentParser();p.add_argument("phase",choices=["timestep","walkers"]);p.add_argument("--dt",type=float);p.add_argument("--root",type=Path,default=ROOT);a=p.parse_args()
    analyze_timestep(a.root) if a.phase=="timestep" else analyze_walkers(a.root,a.dt)
if __name__=="__main__":main()
