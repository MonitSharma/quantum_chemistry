#!/usr/bin/env python3
from __future__ import annotations
import argparse,csv,hashlib,json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from chemistry.fulqrum_bridge.bridge import load_frozen_problem,nested_arm_a_space,build_fulqrum_operator
from chemistry.fulqrum_bridge.benchmark import _initial_vector,_solve_fulqrum
from chemistry.afqmc_bridge.hamiltonian import make_ipie_hamiltonian
from chemistry.afqmc_bridge.trials import make_particle_hole_trial,ipie_variational_energy,support_hash
from chemistry.budget_sqd.determinants import hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
K_R=[1,10,50,100,250,500,1000];K_T=[10,100,500,1000]

def sha_file(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic_json(path,obj):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+".tmp");tmp.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n");tmp.replace(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=ROOT);ap.add_argument("--out",type=Path,default=ROOT/"results/afqmc_q2_2fe2s");a=ap.parse_args();out=a.out
 t=time.time();p=load_frozen_problem(a.root);dets=nested_arm_a_space(p,10000)
 _,qop=build_fulqrum_operator(p)
 solved=_solve_fulqrum(qop,dets,p,_initial_vector(p,10000),backend="csr")
 coeff=np.asarray(solved["coefficients"],dtype=np.float64); energy=float(solved["energy_Eh"]);resid=float(solved["residual_norm_Eh"])
 if abs(np.linalg.norm(coeff)-1)>1e-10: raise RuntimeError("parent normalization failed")
 inp=out/"inputs";inp.mkdir(parents=True,exist_ok=True)
 np.save(inp/"parent_k10000_coefficients.npy",coeff)
 (inp/"parent_k10000_determinants.json").write_text(json.dumps([{"alpha":d.alpha,"beta":d.beta} for d in dets],separators=(",",":"))+"\n")
 rank=sorted(range(len(dets)),key=lambda i:(-float(abs(coeff[i])**2),dets[i].alpha,dets[i].beta))
 ranked=[dets[i] for i in rank];pc=coeff[rank]
 (inp/"parent_ranked_support.json").write_text(json.dumps([{"alpha":d.alpha,"beta":d.beta} for d in ranked],separators=(",",":"))+"\n")
 chol_info_path=out/"validation/cholesky.json"
 system,ham,chol,chi=make_ipie_hamiltonian(p,1e-11);chol_info_path.parent.mkdir(parents=True,exist_ok=True)
 np.save(inp/"chol_vectors.npy",chol)
 chi.update({"hamiltonian_sha256":p.hamiltonian_sha256,"norb":p.norb,"nelec":p.nelec,"orbital_order":"frozen NPZ spatial indices 0..19, unchanged","chol_sha256":sha_file(inp/"chol_vectors.npy")})
 atomic_json(chol_info_path,chi)
 rows=[];parity=[]
 for family,ks in [("reoptimized_topK",K_R),("truncated_parent",K_T)]:
  for k in ks:
   td=ranked[:k]
   if family=="reoptimized_topK":
    v=np.zeros(k);v[0]=1.0
    sol=_solve_fulqrum(qop,td,p,v,backend="csr");c=np.asarray(sol["coefficients"],dtype=float);e=float(sol["energy_Eh"]);pr=float(sol["residual_norm_Eh"])
   else:
    c=np.asarray(pc[:k],dtype=float);c/=np.linalg.norm(c);e=None;pr=None
   trial,loaded=make_particle_hole_trial(td,c,p.norb,p.nelec,k)
   ei,e1,e2=ipie_variational_energy(system,ham,td,c,p.norb)
   if family=="reoptimized_topK": delta=ei-e
   else:
    # Fulqrum expectation for truncated state, not a variational eigensolve.
    from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian
    # energy cross-check uses ipie vs exact sparse quadratic form below.
    mat,_=build_sparse_hamiltonian(td,p.norb,p.h1e,p.eri,p.ecore,p.nelec,workers=1)
    e=float(np.real(np.vdot(c,mat@c)));pr=None;delta=ei-e
   ok=abs(delta)<1e-8
   parity.append({"family":family,"K":k,"fulqrum_or_sparse_energy_Eh":e,"ipie_variational_energy_Eh":ei,"absolute_difference_Eh":abs(delta),"gate_Eh":1e-8,"status":"PASS" if ok else "FAIL",**loaded})
   if not ok: raise RuntimeError(f"TRIAL_PARITY_FAILURE {family} K={k}: {delta}")
   norm=float(np.linalg.norm(c));prob=np.abs(c)**2;entropy=float(-np.sum(prob[prob>0]*np.log(prob[prob>0])))
   ext=None
   if family=="reoptimized_topK":
    from chemistry.budget_sqd.external_residual import evaluate_external_residual
    er=evaluate_external_residual(td,c,e,p.h1e,p.eri,p.ecore,p.nelec,projected_residual_norm=pr)
    ext={"projected_residual_Eh":pr,"external_residual_Eh":er.external_residual_norm,"full_residual_Eh":er.full_residual_norm,"variance_Eh2":er.full_residual_norm**2,"external_candidate_count":er.external_candidate_count}
   entry={"family":family,"K":k,"energy_Eh":e,"E_var_Eh":ei,"delta_parent_Eh":ei-energy,"coefficient_norm":norm,"largest_abs_coefficient":float(np.max(np.abs(c))),"participation_ratio":float(1/np.sum(prob**2)),"coefficient_entropy_nats":entropy,"support_sha256":support_hash(td),"loaded_trial":loaded,"energy_components_Eh":{"one_body":e1,"two_body":e2},**(ext or {})}
   rows.append(entry)
   # immutable per-family trial file for exact reuse in AFQMC
   payload={"family":family,"K":k,"determinants":[{"alpha":d.alpha,"beta":d.beta} for d in td],"coefficients":c.tolist(),"support_sha256":support_hash(td),"hamiltonian_sha256":p.hamiltonian_sha256}
   atomic_json(inp/f"trial_{family}_k{k}.json",payload)
 atomic_json(out/"validation/trial_parity.json",{"status":"PASS","entries":parity})
 atomic_json(out/"inputs/parent_manifest.json",{"parent_K":10000,"determinant_set_hash":hash_determinant_set(dets),"ordered_determinant_hash":ordered_determinant_hash(dets),"parent_energy_Eh":energy,"parent_residual_Eh":resid,"support_sha256":hashlib.sha256((inp/"parent_k10000_determinants.json").read_bytes()).hexdigest(),"coefficients_sha256":sha_file(inp/"parent_k10000_coefficients.npy"),"ranked_support_sha256":sha_file(inp/"parent_ranked_support.json"),"hamiltonian_sha256":p.hamiltonian_sha256,"support_source":"historical K1000 plus frozen Stage 2b Arm A top-10000","solver":"Fulqrum CSR","full_cas_reference_used_to_build_parent":False,"elapsed_s":time.time()-t})
 atomic_json(out/"trial_quality.json",{"parent_energy_Eh":energy,"trials":rows})
 with (out/"trial_quality.csv").open("w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
 print(json.dumps({"status":"PASS_INPUTS_AND_PARITY","parent_Eh":energy,"parent_residual_Eh":resid,"cholesky":chi,"trials":len(rows),"elapsed_s":time.time()-t},indent=2),flush=True)
if __name__=="__main__":main()
