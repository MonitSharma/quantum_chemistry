from __future__ import annotations
import math
from pathlib import Path
import h5py
import numpy as np

def parse_ipie_estimates(path):
    """Read only recorded ipie blocks (not the preallocated unwritten HDF5 tail)."""
    path=Path(path)
    with h5py.File(path,"r") as f:
        groups=sorted(k for k in f.keys() if k.startswith("block_size_"))
        if not groups: raise ValueError("no ipie block_size groups in estimator file")
        out=[]
        for group in groups:
            g=f[group]
            max_block=max(int(x[()]) for x in g["max_block"].values())
            ds=g["data"][sorted(g["data"].keys())[0]]
            arr=np.asarray(ds[:max_block+1])
            labels=g["names"]["energy"][()].decode().split()
            offset=int(g["offset"]["energy"][()])
            if "ETotal" not in labels: raise ValueError("ipie energy estimator lacks ETotal")
            eidx=offset+labels.index("ETotal")
            if arr.ndim!=2 or eidx>=arr.shape[1]: raise ValueError("unexpected ipie energy estimator shape")
            energy=np.real(arr[:,eidx]).astype(float)
            if not len(energy) or not np.all(np.isfinite(energy)): raise ValueError("nonfinite or empty ipie ETotal series")
            out.append({"group":group,"max_block":max_block,"recorded_rows":int(len(energy)),"energy_Eh":energy.tolist(),"header":labels})
    return out

def blocking_summary(energies,discard_blocks=0):
    """Use ipie's Sokal/Geyer style autocorrelation estimate then block means."""
    from ipie.analysis.autocorr import autocorr_gw2010
    x=np.asarray(energies,dtype=float)
    x=x[int(discard_blocks):]
    if len(x)<4: return {"mean_Eh":float(np.mean(x)) if len(x) else float("nan"),"se_Eh":float("nan"),"n_samples":len(x),"equilibration_discarded":discard_blocks,"warning":"fewer than four post-equilibration blocks"}
    tau=float(autocorr_gw2010(x))
    if not math.isfinite(tau): tau=1.0
    bsize=max(1,int(math.ceil(tau)))
    nb=len(x)//bsize
    if nb<2:
        bsize=max(1,len(x)//2);nb=len(x)//bsize
    means=np.asarray([np.mean(x[i*bsize:min((i+1)*bsize,len(x))]) for i in range(nb)])
    return {"mean_Eh":float(np.mean(means)),"se_Eh":float(np.std(means,ddof=1)/np.sqrt(len(means))) if len(means)>1 else float("nan"),"n_samples":int(len(x)),"n_blocks":int(len(means)),"autocorrelation_time_blocks":tau,"blocking_block_size":bsize,"equilibration_discarded":int(discard_blocks),"block_means_Eh":means.tolist()}

def combine_seed_summaries(summaries):
    means=np.asarray([x["mean_Eh"] for x in summaries],dtype=float)
    ses=np.asarray([x["se_Eh"] for x in summaries],dtype=float)
    if len(means)==0: raise ValueError("no independent seed summaries")
    within=float(np.sqrt(np.nansum(ses**2))/len(ses))
    between=float(np.std(means,ddof=1)/np.sqrt(len(means))) if len(means)>1 else float("nan")
    return {"mean_Eh":float(np.mean(means)),"within_seed_se_Eh":within,"between_seed_se_Eh":between,
            "combined_se_Eh":float(np.hypot(within,between)) if np.isfinite(between) else within,
            "n_seeds":int(len(means)),"seed_means_Eh":means.tolist(),"seed_se_Eh":ses.tolist()}
