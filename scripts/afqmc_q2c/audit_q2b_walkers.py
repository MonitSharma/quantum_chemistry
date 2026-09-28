#!/usr/bin/env python3
"""Reference-blind audit of diagnostics actually stored in Q2b HDF5/JSON."""
import argparse, csv, json
from pathlib import Path
import h5py
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from chemistry.afqmc_bridge.q2b_analysis import autocorrelation_stats

def slope(x, y):
    x=np.asarray(x,float); y=np.asarray(y,float)
    if len(x)<3: return None,None
    b=np.polyfit(x,y,1)[0]
    resid=y-np.polyval(np.polyfit(x,y,1),x)
    se=np.sqrt(np.sum(resid**2)/max(1,len(x)-2)/np.sum((x-x.mean())**2))
    return float(b), float(b/se) if se else None

def h5_series(path):
    with h5py.File(path,"r") as f:
        g=f["block_size_1"]
        n=max(int(x[()]) for x in g["max_block"].values())
        arr=np.asarray(g["data"][sorted(g["data"].keys())[0]][:n+1]).real
        wp=[x.decode() if isinstance(x,bytes) else str(x) for x in g["walker_prop_header"][:]]
        out={k:arr[:,i] for i,k in enumerate(wp)}
        for name in g["names"].keys():
            labels=g[f"names/{name}"][()].decode().split()
            off=int(g[f"offset/{name}"][()]); size=int(g[f"size/{name}"][()])
            block=arr[:,off:off+size]
            for ix,label in enumerate(labels): out[f"{name}.{label}"]=block[:,ix]
        return out

def main():
    p=argparse.ArgumentParser(); p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2]); a=p.parse_args()
    base=a.root/"results/afqmc_q2b_2fe2s/equilibration/tau20"; rows=[]; report={"reference_blind":True,"available":[],"unavailable":[],"runs":[]}
    names=("Weight","WeightFactor","HybridEnergy","energy.ETotal","energy.E1Body","energy.E2Body")
    for seed in (2801,2802,2803):
        d=base/f"k1000_w1024_seed{seed}_r8"; meta=json.loads((d/"completed.json").read_text()); series=h5_series(d/"estimators.h5")
        run={"seed":seed,"tau":meta["tau"],"series":{}}
        for name in names:
            key=name if name in series else name.replace("energy.","energy.")
            vals=np.asarray(series[key],float)[1:]; dt=meta["dt"]*meta["steps_per_block"]; t=np.arange(1,len(vals)+1)*dt
            windows=[]
            for start in (5.,7.5,10.,12.5,15.):
                mask=(t>=start)&(t<start+2.5)
                if mask.sum()<10: continue
                x=vals[mask]; ac=autocorrelation_stats(x)
                windows.append({"start_tau":start,"end_tau":start+2.5,"mean":float(x.mean()),"se_autocorr":ac["se_Eh"],"tau_int_blocks":ac["tau_int_blocks"],"ess":ac["effective_samples"]})
            centers=[(w["start_tau"]+w["end_tau"])/2 for w in windows]; means=[w["mean"] for w in windows]
            b,z=slope(centers,means)
            delta=(windows[-1]["mean"]-windows[-2]["mean"]) if len(windows)>=2 else None
            run["series"][name]={"windows":windows,"late_slope_per_tau":b,"late_slope_z_iid":z,"last_window_delta":delta}
            rows.append({"diagnostic":name,"seed":seed,"burn_tau":10,"late_slope":b,"late_slope_z":z,"middle_vs_final_delta":None if len(windows)<3 else windows[-1]["mean"]-windows[-3]["mean"],"autocorrelation":None if not windows else windows[-1]["tau_int_blocks"],"stationarity_flag":"PROXY_ONLY","interpretation":"aggregate block observable; not an individual-walker distribution"})
        run["population_control"]=meta["population_control"]; report["runs"].append(run)
    report["available"]=["global walker weight sum by block","global weight-factor sum by block","aggregate hybrid-energy walker property","guide mixed total/one-body/two-body energies by block","population-control summary"]
    report["unavailable"]=["individual walker weights and ESS","per-walker guide overlap magnitudes/log-overlaps","force-bias norms","per-walker Green functions / orbital occupations","walker orbital matrices and norms","rank-resolved walker distributions"]
    report["q2c_a_classification"]="Q2C_A_INCONCLUSIVE"
    report["reason"]="Q2b HDF5 stores population-level block sums and energy components only; it cannot distinguish a changing walker distribution from a changing estimator. Diagnostic flags above are explicitly aggregate proxies. A short same-seed diagnostic is needed to record overlap and guide one-body population summaries."
    out=a.root/"results/afqmc_q2c_2fe2s/audit"; out.mkdir(parents=True,exist_ok=True)
    (out/"q2b_walker_audit.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    with (out/"q2b_diagnostics.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(json.dumps({"classification":report["q2c_a_classification"],"available":report["available"],"unavailable":report["unavailable"],"rows":len(rows)},indent=2))
if __name__=="__main__": main()
