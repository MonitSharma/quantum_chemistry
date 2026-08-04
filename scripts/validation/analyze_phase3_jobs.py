"""Analyse phase-three raw jobs under the corrected fixed-budget protocol."""
from __future__ import annotations
import csv,json,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
OUT=ROOT/"results"/"budget_sqd_2fe2s"
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
def main():
    ledger=load("emulator_budget_ledger_phase3.json"); prop=load("proposal_supports.json"); asci=[Determinant(int(x["alpha"]),int(x["beta"])) for x in next(x for x in prop["records"] if x["method"]=="asci")["determinants"]]; c=load("matched_classical_continuations_v3.json"); classical=max((r for r in c["rows"] if r["family"]=="common_asci_anchor" and int(r["K"])==100 and int(r["r"])==10 and r["status"]=="ok"),key=lambda r:float(r["gain_Eh"])); npz=np.load(ROOT/"results"/"fe2s2_classical"/"fe2s2_40q_rhf_basis.npz"); rows=[]
    for job in ledger.get("jobs",[]):
        row={"job_identity":job["job_identity"],"target":job.get("target","Helios-1E"),"candidate_id":job["candidate_id"],"variant_id":job.get("variant_id",""),"purpose":job["purpose"],"independent_label":job["independent_label"],"shots":job["shots"],"predicted_hqc":job["predicted_hqc"],"actual_hqc":job["actual_hqc"],"status":job["status"],"source_sha256":job.get("source_sha256"),"parameter_hash":job.get("parameter_hash"),"hugr_hash":job.get("hugr_sha256"),"provider_error":job.get("provider_error")}
        if job["status"]=="completed":
            ordering,meta=rank_quantum_samples(np.load(ROOT/job["sample_path"])["samples"]); aug=build_fixed_budget_augmentation(K=100,r=10,anchor_ordering=asci,proposal_ordering=ordering); row.update({"particle_valid_rate":meta["particle_valid_rate"],"unique_valid_support":len(ordering),"support_status":aug.status,"anchor_size":aug.anchor_size,"returned_r":aug.returned_r,"final_cardinality":aug.final_cardinality,"fallback_used":False,"support_source_is_explicit":True,"ordered_additions":[{"alpha":d.alpha,"beta":d.beta} for d in aug.additions],"addition_hash":aug.additions_hash})
            if aug.status=="ok":
                base=solve_exact_joint_subspace(aug.anchor,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15)); final=solve_exact_joint_subspace(aug.final,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15)); gain=float(base.variational_energy-final.variational_energy); row.update({"fixed_budget_gain_Eh":gain,"strongest_classical_gain_Eh":float(classical["gain_Eh"]),"excess_gain_Eh":gain-float(classical["gain_Eh"]),"solver_residual":final.residual_norm})
        rows.append(row)
    (OUT/"helios_1e_phase3_jobs.json").write_text(json.dumps({"schema_version":1,"target":"Helios-1E","jobs":rows,"physical_jobs_submitted":0},indent=2)+"\n",encoding="utf-8")
    ab=[r for r in rows if r["candidate_id"].startswith("phase3_ablation_")]; (OUT/"circuit_ablation_emulator_results_v2.json").write_text(json.dumps({"schema_version":2,"target":"Helios-1E","rows":ab,"provider_failures_are_not_negative_chemistry_results":True},indent=2)+"\n",encoding="utf-8")
    validity=load("emulator_validity_control_results.json"); validity["phase3_provider_jobs"]=[r for r in rows if r["candidate_id"].startswith("phase3_control_")]; (OUT/"emulator_validity_control_results.json").write_text(json.dumps(validity,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"jobs":len(rows),"completed":sum(r["status"]=="completed" for r in rows),"failed":sum(r["status"]=="failed" for r in rows),"ablation_rows":len(ab)}))
if __name__=="__main__": main()
