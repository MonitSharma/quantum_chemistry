"""Build support-stability and prefix shot-scaling diagnostics."""
from __future__ import annotations
import csv, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
OUT=ROOT/"results"/"budget_sqd_2fe2s"
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
def dets(arr): return [Determinant.from_sqd_convention(np.asarray(row,dtype=bool)) for row in arr]
def transition_class(d, hf):
    def channel(occ_a, occ_b):
        removed=sorted(set(occ_a)-set(occ_b)); added=sorted(set(occ_b)-set(occ_a))
        return tuple(zip(removed, added))
    ao,bo=d.to_occ_list(40); ah,bh=hf.to_occ_list(40)
    return {"excitation_rank":d.excitation_rank(hf),"alpha_rank":len(set(ah)-set(ao)),"beta_rank":len(set(bh)-set(bo)),"alpha_transitions":channel(ah,ao),"beta_transitions":channel(bh,bo),"spin_sector_transition":(len(set(ah)-set(ao)),len(set(bh)-set(bo)))}
def energy_diagnostic(additions, asci, npz):
    additions=list(additions)
    if len(additions)<10: return {"status":"insufficient_support","support_size":len(additions)}
    aug=build_fixed_budget_augmentation(K=100,r=10,anchor_ordering=asci,proposal_ordering=additions)
    if aug.status!="ok": return {"status":aug.status,"support_size":len(additions)}
    base=solve_exact_joint_subspace(aug.anchor,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15))
    final=solve_exact_joint_subspace(aug.final,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15))
    return {"status":"ok","support_size":len(additions),"fixed_budget_gain_Eh":float(base.variational_energy-final.variational_energy)}
def main():
    prop=load("proposal_supports.json"); asci=[Determinant(int(x["alpha"]),int(x["beta"])) for x in next(x for x in prop["records"] if x["method"]=="asci")["determinants"]]; npz=np.load(ROOT/"results"/"fe2s2_classical"/"fe2s2_40q_rhf_basis.npz"); common=load("matched_classical_continuations_v3.json"); best={(r["family"],int(r["K"]),int(r["r"])):max((x for x in common["rows"] if x["family"]==r["family"] and int(x["K"])==int(r["K"]) and int(x["r"])==int(r["r"]) and x["status"]=="ok"),key=lambda x:float(x["gain_Eh"])) for r in common["rows"]}
    jobs=[]; pilot=load("helios_1e_jobs.json");
    for j in pilot.get("completed_jobs",[]): jobs.append({"phase":"pilot","candidate_id":j["candidate_id"],"label":j["label"],"shots":j["shots"],"path":j["raw_path"]})
    ledger=load("emulator_budget_ledger_phase2.json")
    for j in ledger.get("jobs",[]):
        if j.get("status")=="completed": jobs.append({"phase":"phase2","candidate_id":j["candidate_id"],"label":j["independent_label"],"shots":j["shots"],"path":j["sample_path"]})
    scale=[]
    for job in jobs:
        samples=np.load(ROOT/job["path"])["samples"]
        for prefix in (10,25,50,100,200):
            if prefix>len(samples): continue
            ordering,meta=rank_quantum_samples(samples[:prefix]); augmentation=build_fixed_budget_augmentation(K=100,r=10,anchor_ordering=asci,proposal_ordering=ordering)
            row={"phase":job["phase"],"candidate_id":job["candidate_id"],"independent_job_label":job["label"],"raw_job_shots":job["shots"],"prefix_shots":prefix,"unique_valid_support":len(ordering),"novel_valid_support":len([d for d in ordering if d not in set(asci)]),"particle_valid_rate":meta["particle_valid_rate"],"support_status":augmentation.status,"hqc_basis":"prefix is within-job diagnostic; no independent replication claim"}
            if augmentation.status=="ok":
                base=solve_exact_joint_subspace(augmentation.anchor,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15)); final=solve_exact_joint_subspace(augmentation.final,npz["h1e"],npz["eri"],float(npz["ecore"]),(15,15)); gain=float(base.variational_energy-final.variational_energy); row.update({"fixed_budget_gain_Eh":gain,"strongest_classical_gain_Eh":float(best[("common_asci_anchor",100,10)]["gain_Eh"]),"excess_gain_Eh":gain-float(best[("common_asci_anchor",100,10)]["gain_Eh"]),"gain_per_hqc_Eh":None})
            else: row.update({"fixed_budget_gain_Eh":None,"strongest_classical_gain_Eh":float(best[("common_asci_anchor",100,10)]["gain_Eh"]),"excess_gain_Eh":None,"gain_per_hqc_Eh":None})
            scale.append(row)
    (OUT/"shot_scaling_analysis_v2.json").write_text(json.dumps({"schema_version":2,"requested_prefix_shots":[10,25,50,100,200],"rows":scale,"prefixes_not_independent":True,"failed_200_shot_generation2_jobs":"provider_failure"},indent=2)+"\n",encoding="utf-8")
    fields=sorted({k for r in scale for k in r})
    with (OUT/"shot_scaling_analysis_v2.csv").open("w",newline="",encoding="utf-8") as h:
        w=csv.DictWriter(h,fieldnames=fields); w.writeheader(); w.writerows(scale)
    (OUT/"shot_scaling_analysis_v2.md").write_text("# Shot scaling v2\n\nPrefixes are within-job saturation diagnostics, not independent replications. Failed phase-two generation-2 200-shot jobs remain provider failures.\n",encoding="utf-8")
    # Support stability for successful phase-two jobs grouped by candidate.
    phase2=[j for j in jobs if j["phase"]=="phase2"]; overlap=[]; hf=get_hf_determinant(15,15); asci_set=set(asci)
    for i,left in enumerate(phase2):
        left_order,left_meta=rank_quantum_samples(np.load(ROOT/left["path"])["samples"]); sa=set(left_order)
        for right in phase2[i+1:]:
            if right["candidate_id"]!=left["candidate_id"]: continue
            right_order,right_meta=rank_quantum_samples(np.load(ROOT/right["path"])["samples"]); sb=set(right_order)
            # Use the canonical Determinant keys returned by rank_quantum_samples.
            ca=Counter({Determinant(int(k.split(":")[0]),int(k.split(":")[1])):v for k,v in left_meta["frequency"].items()})
            cb=Counter({Determinant(int(k.split(":")[0]),int(k.split(":")[1])):v for k,v in right_meta["frequency"].items()})
            keys=sa|sb; denom=sum(max(ca[x],cb[x]) for x in keys); numerator=sum(min(ca[x],cb[x]) for x in keys)
            shared=(sa&sb)-asci_set; specific_a=(sa-sb)-asci_set; specific_b=(sb-sa)-asci_set
            def classes(ds, key): return sorted({str(transition_class(d,hf)[key]) for d in ds})
            shared_diag=energy_diagnostic([d for d in left_order if d in shared],asci,npz)
            a_diag=energy_diagnostic([d for d in left_order if d in specific_a],asci,npz)
            b_diag=energy_diagnostic([d for d in right_order if d in specific_b],asci,npz)
            overlap.append({"candidate_id":left["candidate_id"],"job_a":left["label"],"job_b":right["label"],"jaccard_support":len(sa&sb)/max(len(sa|sb),1),"weighted_jaccard_frequency":numerator/denom if denom else 0.0,"weighted_numerator":numerator,"weighted_denominator":denom,"shared_novel_determinants":len(shared),"job_specific_novel_a":len(specific_a),"job_specific_novel_b":len(specific_b),"shared_excitation_ranks":sorted({d.excitation_rank(hf) for d in shared}),"shared_alpha_transition_classes":classes(shared,"alpha_transitions"),"shared_beta_transition_classes":classes(shared,"beta_transitions"),"shared_spin_sector_transitions":classes(shared,"spin_sector_transition"),"job_specific_a_energy_diagnostic":a_diag,"job_specific_b_energy_diagnostic":b_diag,"shared_energy_diagnostic":shared_diag,"energy_diagnostic_note":"Separate counterfactual K=100,r=10 subspace gains; not an additive decomposition."})
    (OUT/"support_overlap_analysis_v2.json").write_text(json.dumps({"schema_version":3,"rows":overlap,"metric_definitions":{"weighted_jaccard_frequency":"sum_d min(count_a[d],count_b[d]) / sum_d max(count_a[d],count_b[d]) over valid observed support","energy_diagnostics":"baseline ASCI anchor versus anchor plus the indicated shared or job-specific support, when ten additions are available"},"stability_levels":["exact determinant identities","excitation classes","orbital-transition classes","spin-sector transition classes","counterfactual fixed-budget energy diagnostics"]},indent=2)+"\n",encoding="utf-8")
    with (OUT/"support_overlap_analysis_v2.csv").open("w",newline="",encoding="utf-8") as h:
        fields=sorted({k for r in overlap for k in r}); w=csv.DictWriter(h,fieldnames=fields or ["status"]); w.writeheader(); w.writerows(overlap)
    (OUT/"support_stability_summary.md").write_text("# Support stability summary\n\nExact determinant overlap, frequency-weighted overlap, shared novel support, and job-specific novel support are reported per successful same-candidate phase-two job pair. Prefix streams are excluded from independent-job statistics.\n",encoding="utf-8")
    print(json.dumps({"scaling_rows":len(scale),"overlap_rows":len(overlap)}))
if __name__=="__main__": main()
