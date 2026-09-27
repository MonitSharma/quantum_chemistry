#!/usr/bin/env python3
from __future__ import annotations
import argparse,json,math,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
def plateau(energy,window_blocks=40):
    x=np.asarray(energy,dtype=float)[1:]
    if len(x)<4*window_blocks:return {"plateau":False,"reason":"insufficient propagation blocks","n_blocks":len(x)}
    bins=[]
    for start in range(0,len(x),window_blocks):
        v=x[start:start+window_blocks]
        if len(v)>=max(5,window_blocks//2):bins.append({"start_block":start+1,"end_block":start+len(v),"mean_Eh":float(np.mean(v)),"se_Eh":float(np.std(v,ddof=1)/math.sqrt(len(v)))})
    diffs=[]
    for a,b in zip(bins,bins[1:]):
        d=abs(a["mean_Eh"]-b["mean_Eh"]);tol=max(0.0005,2*math.hypot(a["se_Eh"],b["se_Eh"]))
        diffs.append({"left_end_block":a["end_block"],"right_end_block":b["end_block"],"abs_delta_Eh":d,"tolerance_Eh":tol,"stable":d<=tol})
    last=diffs[-3:]
    ok=len(last)==3 and all(x["stable"] for x in last)
    discard=int(bins[-4]["start_block"]) if ok and len(bins)>=4 else (int(bins[-3]["start_block"]) if ok else None)
    return {"plateau":ok,"reason":"last three adjacent block-window changes within max(0.5 mEh, 2 SE)" if ok else "late-time drift remains or too few windows","n_blocks":len(x),"window_blocks":window_blocks,"window_means":bins,"adjacent_window_differences":diffs,"proposed_equilibration_discard_blocks":discard}
def main():
    p=argparse.ArgumentParser();p.add_argument("--stage",required=True);p.add_argument("--root",type=Path,default=ROOT);a=p.parse_args()
    base=a.root/"results/afqmc_q2_2fe2s"/a.stage;rows=[]
    for f in sorted(base.rglob("completed.json")):
        r=json.loads(f.read_text())
        if r.get("status")!="COMPLETE":continue
        q=plateau(r["energy_series_Eh"])
        rows.append({"family":r["family"],"K":r["K"],"seed":r["seed"],"dt":r["dt"],"walkers":r["walkers_total"],"wall_seconds":r["wall_seconds"],**q})
    ks=sorted(set(r["K"] for r in rows));summary={k:all(x["plateau"] for x in rows if x["K"]==k) and len([x for x in rows if x["K"]==k])>=3 for k in ks}
    doc={"stage":a.stage,"status":"PLATEAU" if summary and all(summary.values()) else "NEEDS_LONGER_EQUILIBRATION","plateau_by_K":summary,"runs":rows,"method":"40 recorded estimator blocks per bin; discard initial block; require last three adjacent window means to agree within max(0.5 mEh,2 estimated window SE); no reference energy used"}
    out=a.root/"results/afqmc_q2_2fe2s/convergence"/f"{a.stage}_equilibration.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n");print(json.dumps({"status":doc["status"],"plateau_by_K":summary,"summary":str(out)},indent=2))
if __name__=="__main__":main()
