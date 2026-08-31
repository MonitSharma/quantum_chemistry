"""Sample the exact first-order coherent residual distribution P(a) ∝ |g_a|²."""
from __future__ import annotations

import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from pyscf.tools import fcidump
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def main() -> int:
    ap=argparse.ArgumentParser(); ap.add_argument("--source-dir",required=True,type=Path); ap.add_argument("--core-json",required=True,type=Path); ap.add_argument("--core-k",required=True,type=int); ap.add_argument("--output",required=True,type=Path); ap.add_argument("--seeds",nargs="+",type=int,default=list(range(32))); args=ap.parse_args(); started=time.perf_counter()
    source=args.source_dir.resolve(); cp=json.loads(args.core_json.read_text()); row=next(x for x in cp["cores"] if int(x["k"])==args.core_k); core=[Determinant(int(d["alpha"]),int(d["beta"])) for d in row["determinants"]]; core_set=set(core); inp=fcidump.read(str(source/"input.fcidump"),verbose=0); h1=np.load(source/"final_h1.npy"); eri=np.load(source/"final_eri.npy"); ecore=float(inp.get("ECORE",0.0)); norb=h1.shape[0]; sector=(core[0].alpha.bit_count(),core[0].beta.bit_count()); Hcc=build_hamiltonian_matrix(core,norb,h1,eri,ecore,nelec=sector); core_energy=float(np.linalg.eigvalsh(Hcc)[0]); coeff=np.asarray(np.linalg.eigh(Hcc)[1][:,0]); idx={d:i for i,d in enumerate(core)}; g={}; m={}
    for parent in core:
        for target in connected_determinants(parent,norb):
            if target in core_set: continue
            term=joint_matrix_element(parent,target,norb,h1,eri,ecore)*float(coeff[idx[parent]]); g[target]=g.get(target,0.0)+term; m[target]=m.get(target,0.0)+term*term
    candidates=list(g); c=np.asarray([g[d]**2 for d in candidates]); mi=np.asarray([m[d] for d in candidates]); diag=np.asarray([_diagonal(d,norb,h1,eri,ecore) for d in candidates]); u=c/np.maximum(np.abs(core_energy-diag),1e-8); p=c/c.sum(); order=np.argsort(-u,kind="stable"); deterministic=[]
    for b in (100,250,500,1000):
        chosen=[candidates[int(i)] for i in order[:min(b,len(candidates))]]; H=build_hamiltonian_matrix(core+chosen,norb,h1,eri,ecore,nelec=sector); e=float(np.linalg.eigvalsh(H)[0]); deterministic.append({"budget":b,"gain_mha":(core_energy-e)*1000,"top_u_recall":1.0})
    rows=[]
    for seed in args.seeds:
        rng=np.random.default_rng(seed)
        for b in (100,250,500,1000):
            n=min(b,len(candidates)); chosen_idx=rng.choice(len(candidates),size=n,replace=False,p=p); chosen=[candidates[int(i)] for i in chosen_idx]; H=build_hamiltonian_matrix(core+chosen,norb,h1,eri,ecore,nelec=sector); e=float(np.linalg.eigvalsh(H)[0]); rows.append({"seed":seed,"budget":b,"unique_candidates":len(set(chosen)),"gain_mha":(core_energy-e)*1000,"top_u_recall":float(len(set(chosen_idx).intersection(set(order[:n])))/max(n,1))})
    summary={}
    for b in (100,250,500,1000):
        vals=[x["gain_mha"] for x in rows if x["budget"]==b]; recall=[x["top_u_recall"] for x in rows if x["budget"]==b]; summary[str(b)]={"mean_gain_mha":float(np.mean(vals)),"median_gain_mha":float(np.median(vals)),"p10_gain_mha":float(np.quantile(vals,.1)),"p90_gain_mha":float(np.quantile(vals,.9)),"mean_top_u_recall":float(np.mean(recall))}
    out={"status":"PASS","fcidump_sha256":hashlib.sha256((source/"input.fcidump").read_bytes()).hexdigest(),"core_k":args.core_k,"core_energy_eh":core_energy,"candidate_pool_size":len(candidates),"distribution":"P_FO(a) proportional to |sum_i H_ai c_i|^2","deterministic_en_pt2":deterministic,"seeds":args.seeds,"summary_by_budget":summary,"trials":rows,"coherence_promotion_gate":"COHERENT_RESIDUAL_SAMPLING_PROMISING" if summary["500"]["mean_gain_mha"]>=0.25*deterministic[2]["gain_mha"] else "COHERENT_RESIDUAL_SAMPLING_WEAK","wall_seconds":time.perf_counter()-started}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n"); print(json.dumps(out,indent=2,sort_keys=True)); return 0
if __name__=="__main__": raise SystemExit(main())
