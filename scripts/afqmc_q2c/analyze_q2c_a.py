#!/usr/bin/env python3
"""Reference-blind Q2c-A analysis of saved Q2b and read-only diagnostic outputs."""
import argparse, csv, json, sys
from pathlib import Path
import h5py
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.afqmc_bridge.q2b_analysis import autocorrelation_stats, weighted_slope

def read_h5(path):
    with h5py.File(path,"r") as f:
        g=f["block_size_1"]; n=max(int(v[()]) for v in g["max_block"].values())
        a=np.asarray(g["data"][sorted(g["data"].keys())[0]][:n+1]).real
        nwp=int(g["num_walker_props"][()])
        out={}
        for k in g["names"].keys():
            labels=g[f"names/{k}"][()].decode().split()
            off=int(g[f"offset/{k}"][()]); size=int(g[f"size/{k}"][()])
            for ix,label in enumerate(labels): out[f"{k}.{label}"]=a[:,off+ix]
        headers=[x.decode() if isinstance(x,bytes) else str(x) for x in g["walker_prop_header"][:]]
        out.update({label:a[:,i] for i,label in enumerate(headers)})
        out["_raw"]=a
        return out

def window(values, first=2.5, width=2.5, dt=.025):
    x=np.asarray(values,float)[1:]; t=np.arange(1,len(x)+1)*dt; ret=[]
    start=first
    while start+width <= t[-1]+1e-9:
        y=x[(t>=start)&(t<start+width)]
        if len(y)>=8:
            ac=autocorrelation_stats(y)
            ret.append({"start_tau":start,"end_tau":start+width,"mean":float(y.mean()),"se_autocorr":ac["se_Eh"],"tau_int_blocks":ac["tau_int_blocks"],"ess":ac["effective_samples"],"n":len(y)})
        start+=width
    return ret

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",type=Path,default=ROOT); a=ap.parse_args()
    outdir=a.root/"results/afqmc_q2c_2fe2s/audit"; outdir.mkdir(parents=True,exist_ok=True)
    q2b=a.root/"results/afqmc_q2b_2fe2s/equilibration/tau20"
    series={}
    for seed in (2801,2802,2803):
        d=q2b/f"k1000_w1024_seed{seed}_r8"; x=read_h5(d/"estimators.h5")
        for key in ("Weight","WeightFactor","HybridEnergy","energy.ETotal","energy.E1Body","energy.E2Body"):
            series[f"q2b_seed{seed}_{key}"]=np.asarray(x[key])
    diagnostic_dir=a.root/"results/afqmc_q2c_2fe2s/audit/tau10_seed2801_readonly/k1000_w1024_seed2801_r8"
    complete=diagnostic_dir/"completed.json"
    if not complete.exists(): raise SystemExit("Diagnostic run has not completed")
    meta=json.loads(complete.read_text()); x=read_h5(diagnostic_dir/"estimators.h5")
    diag_names=x.keys()
    raw=x["_raw"]; g=h5py.File(diagnostic_dir/"estimators.h5","r")
    try:
        grp=g["block_size_1"]; off=int(grp["offset"]["walker_diagnostics"][()]); size=int(grp["size"]["walker_diagnostics"][()])
        labels=grp["names"]["walker_diagnostics"][()].decode().split(); d=raw[:,off:off+size]
    finally:g.close()
    ix={k:i for i,k in enumerate(labels)}; nwalk=meta["total_walkers"]
    w=d[:,ix["weight_sum"]]; w2=d[:,ix["weight_square_sum"]]
    ess=np.divide(w*w,w2,out=np.zeros_like(w),where=w2>0)
    ess_ratio=ess/nwalk
    count=d[:,ix["walker_count"]]
    logmean=d[:,ix["log_overlap_sum"]]/count
    logvar=np.maximum(0,d[:,ix["log_overlap_square_sum"]]/count-logmean*logmean)
    nearfrac=d[:,ix["near_zero_overlap_count"]]/count
    occ={}; occvar={}
    for spin in ("a","b"):
        num=np.column_stack([d[:,ix[f"occ_{spin}_num_{i:02d}"]] for i in range(20)])
        sq=np.column_stack([d[:,ix[f"occ_{spin}_square_num_{i:02d}"]] for i in range(20)])
        occ[spin]=num/w[:,None]
        occvar[spin]=np.maximum(0.0,sq/w[:,None]-occ[spin]**2)
    allseries={"energy_guide":np.asarray(x["energy.ETotal"]),"ess_ratio":ess_ratio,"log_overlap_mean":logmean,"log_overlap_variance":logvar,"near_zero_overlap_fraction":nearfrac}
    for spin in ("a","b"):
        allseries[f"mean_occupation_distribution_variance_{spin}"]=np.mean(occvar[spin],axis=1)
        for i in range(20): allseries[f"occupation_{spin}_{i:02d}"]=occ[spin][:,i]
    summaries={}
    for key,vals in allseries.items():
        wins=window(vals,dt=meta["dt"]*meta["steps_per_block"])
        centers=[(v["start_tau"]+v["end_tau"])/2 for v in wins]
        fit=weighted_slope([dict(start_tau=q["start_tau"],end_tau=q["end_tau"],mean_Eh=q["mean"],se_iid_Eh=q["se_autocorr"]) for q in wins]) if len(wins)>=3 else {"slope_Eh_per_tau":None,"z_score":None}
        summaries[key]={"windows":wins,"late_slope":fit,"stationarity_flag":"descriptive_only"}
    q2b_energy={}
    for seed in (2801,2802,2803):
        vals=series[f"q2b_seed{seed}_energy.ETotal"]
        q2b_energy[str(seed)]=window(vals,first=2.5,dt=.025)
    q2b_current=json.loads((q2b/f"k1000_w1024_seed2801_r8/completed.json").read_text())["energy_series_Eh"]
    new_energy=meta["energy_series_Eh"]
    overlap=max(abs(float(a)-float(b)) for a,b in zip(new_energy,q2b_current[:len(new_energy)]))
    result={"reference_blind":True,"classification":"PENDING_JUDGMENT","diagnostic_seed":meta["seed"],"tau":meta["tau"],"configuration":{"K":1000,"walkers":nwalk,"ranks":meta["mpi_ranks"],"dt":meta["dt"],"steps_per_block":meta["steps_per_block"]},"same_seed_energy_max_abs_difference_Eh":overlap,"same_seed_rows":len(new_energy),"series":summaries,"q2b_energy_windows":q2b_energy,"diagnostic_observations":{"mean_ess_ratio":float(np.mean(ess_ratio[1:])),"min_ess_ratio":float(np.min(ess_ratio[1:])),"log_overlap_mean_start":float(logmean[1]),"log_overlap_mean_final":float(logmean[-1]),"near_zero_overlap_fraction_max":float(np.max(nearfrac)),"alpha_occupation_rms_early_late":float(np.sqrt(np.mean((occ["a"][-100:].mean(axis=0)-occ["a"][100:200].mean(axis=0))**2))),"beta_occupation_rms_early_late":float(np.sqrt(np.mean((occ["b"][-100:].mean(axis=0)-occ["b"][100:200].mean(axis=0))**2)))},"mutability_guard":"passed in every estimator call if run completed"}
    (outdir/"q2c_a_analysis.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    fig,axes=plt.subplots(4,1,figsize=(11,12),sharex=True)
    t=np.arange(len(new_energy))*meta["dt"]*meta["steps_per_block"]
    axes[0].plot(t,new_energy,color="black",lw=1.0,label="Q2c diagnostic seed 2801")
    for seed in (2801,2802,2803):
        qx=read_h5(q2b/f"k1000_w1024_seed{seed}_r8"/"estimators.h5")
        qt=np.arange(len(qx["energy.ETotal"]))*0.025
        axes[0].plot(qt,qx["energy.ETotal"],alpha=.45,lw=.65,label=f"Q2b seed {seed}")
    axes[0].set_ylabel("Guide E (Eh)"); axes[0].legend(ncol=2,fontsize=8)
    axes[1].plot(t,ess_ratio,color="#3366aa"); axes[1].set_ylabel("Walker ESS / N")
    axes[2].plot(t,logmean,color="#aa6633"); axes[2].set_ylabel("Mean log |guide overlap|")
    for spin,color in (("a","#228833"),("b","#cc6677")):
        for i in range(20):
            axes[3].plot(t,occ[spin][:,i],color=color,alpha=.25,lw=.6)
    axes[3].set_ylabel("Guide orbital population"); axes[3].set_xlabel("Imaginary time τ")
    fig.suptitle("2Fe–2S Q2c-A: reference-blind walker diagnostics")
    fig.tight_layout()
    fig.savefig(outdir/"q2c_a_walker_diagnostics.png",dpi=180)
    plt.close(fig)
    with (outdir/"q2c_a_windows.csv").open("w",newline="") as f:
        wri=csv.writer(f,lineterminator="\n"); wri.writerow(["diagnostic","start_tau","end_tau","mean","autocorrelation_se","tau_int_blocks","ess","n"])
        for key,v in summaries.items():
            for row in v["windows"]: wri.writerow([key,row["start_tau"],row["end_tau"],row["mean"],row["se_autocorr"],row["tau_int_blocks"],row["ess"],row["n"]])
    print(json.dumps({"same_seed_energy_max_abs_difference_Eh":overlap,"observations":result["diagnostic_observations"],"path":str(outdir/"q2c_a_analysis.json")},indent=2))
if __name__=="__main__": main()
