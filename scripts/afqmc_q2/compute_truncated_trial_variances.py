#!/usr/bin/env python3
from __future__ import annotations
import json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from chemistry.fulqrum_bridge.bridge import load_frozen_problem
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian
from chemistry.budget_sqd.external_residual import evaluate_external_residual

def main():
 p=load_frozen_problem(ROOT);out=ROOT/"results/afqmc_q2_2fe2s";q=json.loads((out/"trial_quality.json").read_text());lookup={(x["family"],x["K"]):x for x in q["trials"]}; records=[];t0=time.time()
 for k in (10,100,500,1000):
  t=json.loads((out/"inputs"/f"trial_truncated_parent_k{k}.json").read_text())
  ds=[Determinant(int(x["alpha"]),int(x["beta"])) for x in t["determinants"]];c=np.asarray(t["coefficients"],dtype=float);e=float(lookup[("truncated_parent",k)]["E_var_Eh"])
  matrix,stats=build_sparse_hamiltonian(ds,p.norb,p.h1e,p.eri,p.ecore,p.nelec,workers=1)
  projected=float(np.linalg.norm(matrix@c-e*c))
  er=evaluate_external_residual(ds,c,e,p.h1e,p.eri,p.ecore,p.nelec,projected_residual_norm=projected)
  info={"projected_residual_Eh":projected,"external_residual_Eh":er.external_residual_norm,"full_residual_Eh":er.full_residual_norm,"variance_Eh2":er.full_residual_norm**2,"external_candidate_count":er.external_candidate_count,"selected_nnz":int(matrix.nnz)}
  lookup[("truncated_parent",k)].update(info);records.append({"K":k,**info});print(json.dumps(records[-1]),flush=True)
 q["truncated_parent_variance_status"]="PASS";q["truncated_parent_variances"]=records;(out/"trial_quality.json").write_text(json.dumps(q,indent=2,sort_keys=True)+"\n")
 fields=list(dict.fromkeys(key for row in q["trials"] for key in row))
 import csv
 with (out/"trial_quality.csv").open("w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");w.writeheader();w.writerows(q["trials"])
 (out/"validation/truncated_variances.json").write_text(json.dumps({"status":"PASS","hamiltonian_sha256":p.hamiltonian_sha256,"trials":records,"wall_seconds":time.time()-t0},indent=2,sort_keys=True)+"\n")
 print(json.dumps({"status":"PASS","wall_seconds":time.time()-t0}),flush=True)
if __name__=="__main__":main()
