"""Frozen offline K_C=100 RC-HSQD engineering comparison; no oracle/provider."""
from __future__ import annotations
import hashlib,json,platform,resource,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import Determinant,hash_determinant_set
from chemistry.budget_sqd.external_residual import evaluate_external_residual
from chemistry.budget_sqd.residual_features import ResidualFeatureArtifact,compress_external_residual_profiled
from chemistry.budget_sqd.residual_hsqd_sampler import make_reference_manifest,propose_rc_hsqd,propose_dephased,propose_feature_blind
from chemistry.budget_sqd.matched_feature_proposer import propose_matched_feature_classical,propose_sector_random
from chemistry.budget_sqd.half_space_decoder import decode_half_space
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

def rss():
 x=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 return int(x if sys.platform=="darwin" else x*1024)
def main():
 base=ROOT/"results/residual_hsqd/k100_engineering"
 coredata=json.loads((base/"core_manifest.json").read_text()); core=tuple(Determinant(int(x["alpha"]),int(x["beta"])) for x in coredata["determinants"])
 fd=json.loads((base/"residual_features.json").read_text()); features=ResidualFeatureArtifact(fd["schema_version"],fd["hamiltonian_hash"],fd["core_hash"],fd["norb"],tuple(fd["nelec"]),fd["external_residual_norm"],tuple(fd["alpha_marginals"]),tuple(fd["beta_marginals"]),tuple(tuple(r) for r in fd["alpha_pair_moments"]),tuple(tuple(r) for r in fd["beta_pair_moments"]),tuple(tuple(x) for x in fd["excitation_class_weights"]),tuple(tuple(x) for x in fd["feature_definition"]),fd["feature_hash"])
 sys=CanonicalSystem.load(ROOT/"results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
 # Prospectively reproduce feature extraction solely to separately measure construction and compression.
 c=np.asarray(coredata["coefficients"]); e=float(coredata["energy_Eh"])
 t=time.perf_counter(); ext=evaluate_external_residual(core,c,e,sys.h1e,sys.eri,sys.ecore,sys.nelec,projected_residual_norm=coredata.get("projected_residual_norm_Eh") or 0.); external_s=time.perf_counter()-t
 profiled,ft=compress_external_residual_profiled(ext,core,norb=sys.norb,nelec=sys.nelec,hamiltonian_hash=sys.sha256)
 if profiled.feature_hash!=features.feature_hash: raise RuntimeError("recomputed canonical feature artifact differs from frozen K100 hash")
 residual_norm=ext.external_residual_norm; candidate_count=ext.external_candidate_count; del ext
 out=ROOT/"results/residual_hsqd/k100_quantum_engineering_v1"; out.mkdir(parents=True,exist_ok=True)
 (out/"feature_timing.json").write_text(json.dumps({"external_residual_construction_seconds":external_s,**ft,"external_candidate_count":candidate_count,"feature_hash":features.feature_hash,"K_C":100,"oracle_access":False},indent=2)+"\n")
 allrows=[]; seedrows=[]
 for seed in (20261001,20261002,20261003):
  refs=make_reference_manifest(core,samples=512,seed=seed,norb=sys.norb)
  (out/f"references_{seed}.json").write_text(json.dumps(refs.__dict__,indent=2)+"\n")
  arms={}; runtimes={}
  t=time.perf_counter(); arms["sector_random"]=propose_sector_random(norb=sys.norb,nelec=sys.nelec,samples_per_spin=512,seed=seed); runtimes["sector_random"]=time.perf_counter()-t
  t=time.perf_counter(); arms["feature_spin_swap"]=propose_matched_feature_classical(features,core,samples_per_spin=512,seed=seed,reference_manifest=refs); runtimes["feature_spin_swap"]=time.perf_counter()-t
  t=time.perf_counter(); a,b,meta=propose_rc_hsqd(features,refs,seed=seed); arms["coherent_rc_hsqd"]=(type("P",(),{"alpha":a,"beta":b})()); runtimes["coherent_rc_hsqd"]=meta["runtime_seconds"]
  t=time.perf_counter(); a,b=propose_dephased(features,refs,seed=seed); arms["dephased_givens"]=(type("P",(),{"alpha":a,"beta":b})()); runtimes["dephased_givens"]=time.perf_counter()-t
  t=time.perf_counter(); a,b=propose_feature_blind(features,refs,seed=seed); arms["feature_blind"]=(type("P",(),{"alpha":a,"beta":b})()); runtimes["feature_blind"]=time.perf_counter()-t
  (out/f"circuit_manifest_{seed}.json").write_text(json.dumps(meta["specs"],indent=2)+"\n")
  rows=[]; gains={}
  for name,proposal in arms.items():
   gains[name]={}
   for B in (25,50,100):
    dec=decode_half_space(proposal.alpha,proposal.beta,core,norb=sys.norb,nelec=sys.nelec,B=B,pair_candidate_cap=20000)
    row={"seed":seed,"proposer":name,"B":B,"samples_per_spin":512,"proposal_runtime_seconds":runtimes[name],"unique_alpha":dec.unique_alpha,"unique_beta":dec.unique_beta,"pairs_considered":dec.pairs_considered,"returned_B":dec.returned_B,"support_status":dec.status,"decoder_runtime_seconds":dec.pairing_runtime_seconds+dec.screening_runtime_seconds,"decoder_hash":dec.decoder_hash,"reference_circuit_count":meta["reference_circuit_count"] if name=="coherent_rc_hsqd" else None,"total_spin_sector_shots":meta["total_spin_sector_shots"] if name=="coherent_rc_hsqd" else None,"gates_max_per_circuit":meta["gates_max"] if name=="coherent_rc_hsqd" else None,"gates_mean_per_circuit":meta["gates_mean"] if name=="coherent_rc_hsqd" else None,"sparse_support_max":meta["support_max"] if name=="coherent_rc_hsqd" else None,"sparse_support_mean":meta["support_mean"] if name=="coherent_rc_hsqd" else None,"peak_rss_bytes":rss(),"oracle_access":False}
    if dec.returned_B==B:
     t=time.perf_counter(); solved=solve_exact_joint_subspace(list(core)+list(dec.additions),sys.h1e,sys.eri,sys.ecore,sys.nelec,tolerance=1e-9); row["rediagonalization_runtime_seconds"]=time.perf_counter()-t; row["E_core_Eh"]=coredata["energy_Eh"]; row["E_aug_Eh"]=solved.variational_energy; row["G_Eh"]=coredata["energy_Eh"]-solved.variational_energy; gains[name][B]=row["G_Eh"]; row["peak_rss_bytes"]=max(rss(),solved.peak_rss_bytes)
    else: row["rediagonalization_runtime_seconds"]=None; row["E_core_Eh"]=coredata["energy_Eh"]; row["E_aug_Eh"]=None; row["G_Eh"]=None
    rows.append(row)
  for B in (25,50,100):
   if all(B in gains[x] for x in ("coherent_rc_hsqd","dephased_givens","feature_spin_swap")):
    gc=max(gains["dephased_givens"][B],gains["feature_spin_swap"][B]); coh=gains["coherent_rc_hsqd"][B]
    seedrows.append({"seed":seed,"B":B,"G_coherent":coh,"G_classical_max":gc,"X_coh":coh-gains["dephased_givens"][B],"X_Q":coh-gc})
  allrows.extend(rows)
  (out/f"proposal_rows_{seed}.json").write_text(json.dumps(rows,indent=2)+"\n")
 summary=[]
 for B in (25,50,100):
  z=[x for x in seedrows if x["B"]==B]
  if z: summary.append({"B":B,**{k:{"mean":float(np.mean([x[k] for x in z])),"sample_std":float(np.std([x[k] for x in z],ddof=1))} for k in ("G_coherent","G_classical_max","X_coh","X_Q")}})
 result={"schema_version":1,"status":"K100_QUANTUM_ENGINEERING_ONLY","K_C":100,"budgets":[25,50,100],"seeds":[20261001,20261002,20261003],"samples_per_spin":512,"feature_hash":features.feature_hash,"core_hash":hash_determinant_set(core),"external_residual_norm_Eh":residual_norm,"oracle_access":False,"provider_calls":0,"hardware_calls":0,"feature_timing":ft,"external_residual_construction_seconds":external_s,"records":allrows,"seed_contrasts":seedrows,"summary":summary,"platform":platform.platform(),"peak_rss_bytes":rss()}
 (out/"engineering_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
 print(json.dumps({"feature_timing":result["feature_timing"],"summary":summary,"output":str(out)},indent=2))
if __name__=="__main__": main()
