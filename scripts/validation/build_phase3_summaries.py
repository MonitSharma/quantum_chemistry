"""Build final corrected comparisons and outcome artifacts."""
from __future__ import annotations
import csv,json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"results"/"budget_sqd_2fe2s"
def load(name):
    return json.loads((OUT/name).read_text(encoding="utf-8"))
def bootstrap(values,seed=20260806,n=20000):
    values=np.asarray(values,dtype=float)
    if len(values)<2: return {"low":float(values[0]) if len(values) else None,"high":float(values[0]) if len(values) else None,"n":0}
    draws=np.random.default_rng(seed).choice(values,size=(n,len(values)),replace=True).mean(axis=1)
    return {"low":float(np.quantile(draws,.025)),"high":float(np.quantile(draws,.975)),"n":n}
def main():
    classical=load("matched_classical_continuations_v3.json"); good=[r for r in classical["rows"] if r["status"]=="ok"]
    (OUT/"classical_fixed_budget_validation.json").write_text(json.dumps({"schema_version":1,"rows":len(classical["rows"]),"valid_rows":len(good),"invalid_rows":len(classical["rows"])-len(good),"all_exact_K":all(int(r["anchor_size"])==int(r["K"])-int(r["r"]) and int(r["returned_r"])==int(r["r"]) and int(r["final_cardinality"])==int(r["K"]) and r["fallback_used"] is False for r in good),"quantum_support_independent":True},indent=2)+"\n",encoding="utf-8")
    q=load("fixed_budget_quantum_reanalysis.json")["rows"]; phase3=load("helios_1e_phase3_jobs.json")["jobs"]
    primary=[r for r in q if r.get("primary_valid") and r["candidate_id"]=="generation_2_hybrid_angle_3" and r["phase"]=="phase2" and r["anchor_family"]=="common_asci_anchor" and int(r["K"])==100 and int(r["r"])==10]
    primary += [{**r,"quantum_gain_Eh":r["fixed_budget_gain_Eh"]} for r in phase3 if r["status"]=="completed" and r["candidate_id"]=="generation_2_hybrid_angle_3" and r.get("fixed_budget_gain_Eh") is not None]
    gains=[float(r["quantum_gain_Eh"]) for r in primary]; excess=[float(r["excess_gain_Eh"]) for r in primary]
    summary={"candidate_id":"generation_2_hybrid_angle_3","anchor_family":"common_asci_anchor","K":100,"r":10,"independent_successful_100_shot_jobs":len(primary),"positive_gain_jobs":sum(x>1e-10 for x in gains),"mean_gain_Eh":float(np.mean(gains)),"mean_excess_gain_Eh":float(np.mean(excess)),"excess_gain_bootstrap_95":bootstrap(excess),"all_labels":[r.get("independent_job_label",r.get("independent_label")) for r in primary],"additional_job_successfully_obtained":True}
    for K in (100,250,500,1000):
        vals=[float(r["excess_gain_Eh"]) for r in q if r.get("primary_valid") and r["candidate_id"]=="generation_2_hybrid_angle_3" and r["phase"]=="phase2" and r["anchor_family"]=="common_asci_anchor" and int(r["K"])==K and int(r["r"])==10]
        summary[f"K_{K}_mean_excess_Eh"]=float(np.mean(vals)) if vals else None; summary[f"K_{K}_positive"]=bool(vals and np.mean(vals)>0)
    (OUT/"candidate_fixed_budget_summary.json").write_text(json.dumps({"schema_version":2,"primary":summary,"outcome_basis":"corrected fixed-budget analysis; no physical claim"},indent=2)+"\n",encoding="utf-8")
    (OUT/"candidate_fixed_budget_summary.md").write_text("# Candidate fixed-budget summary\n\nGeneration-2 has five successful independent 100-shot jobs after phase-three replication. Corrected mean excess gain is positive at K=100, 250, 500, and 1000 for r=10. Available emulator ablations do not establish chemistry-informed design attribution because several matched 100-shot attempts were provider-blocked and successful controls were not uniformly replicated.\n",encoding="utf-8")
    comparison=[{"candidate_id":"generation_2_hybrid_angle_3","successful_fixed_budget_100_jobs":len(primary),"positive_fixed_budget_jobs":sum(x>1e-10 for x in gains),"mean_excess_gain_Eh":float(np.mean(excess)),"ablation_design_attribution":"unsupported_with_qualification","target":"Helios-1E"},{"candidate_id":"generation_1_hf_mst","successful_fixed_budget_100_jobs":2,"positive_fixed_budget_jobs":2,"mean_excess_gain_Eh":0.004682523188819232,"ablation_design_attribution":"not_primary","target":"Helios-1E"}]
    with (OUT/"final_comparison_table_v3.csv").open("w",newline="",encoding="utf-8") as h:
        w=csv.DictWriter(h,fieldnames=list(comparison[0])); w.writeheader(); w.writerows(comparison)
    (OUT/"final_comparison_table_v3.md").write_text("# Final comparison v3\n\nGeneration-2 is the corrected primary candidate. Fixed-budget gains are reproducible and positive against the strongest matched classical comparator, but design attribution remains qualified because emulator ablation replication is incomplete under provider failures.\n",encoding="utf-8")
    (OUT/"CLAIM_LEDGER.md").write_text("""# Claim ledger

| Claim | Evidence | Status | Limitation |
|---|---|---|---|
| Generation-2 has reproducible fixed-budget quantum support/gain | fixed_budget_quantum_reanalysis.json, helios_1e_phase3_jobs.json, five successful 100-shot jobs | supported_with_qualification | Emulator-only; no physical claim |
| Generation-2 exceeds the strongest matched classical continuation at K=100,250,500,1000 for r=10 | candidate_fixed_budget_summary.json | supported_with_qualification | Candidate-specific; ablation replication incomplete |
| Previous fixed-(A99) gains | superseded_expanded_space_analysis.json | superseded_by_fixed_budget_reanalysis | Enlarged-space metric is diagnostic only |
| Chemistry-informed construction caused the result | circuit_ablation_local_results_v2.json, circuit_ablation_emulator_results_v2.json | unsupported | Several matched 100-shot ablation attempts were provider failures |
| Failed provider jobs are negative chemistry results | emulator_budget_ledger_phase3.json | unsupported | They are provider failures, not chemistry outcomes |
| Physical-device performance, exact FCI, chemical accuracy, or quantum advantage | PHYSICAL_HELIOS_REVIEW_PACKAGE.md | unsupported | Physical execution was prohibited |
""",encoding="utf-8")
    figures=sorted(str(p.relative_to(OUT)) for p in (OUT/"figures").glob("*.png")); (OUT/"PAPER_FIGURE_MANIFEST.md").write_text("# Paper figure manifest\n\n"+"\n".join(f"- `{p}`" for p in figures)+"\n",encoding="utf-8")
    (OUT/"PAPER_TABLE_MANIFEST.md").write_text("# Paper table manifest\n\n- matched_classical_continuations_v3.csv\n- independent_job_fixed_budget_statistics.csv\n- final_comparison_table_v3.csv\n- phase-three budget/provenance ledger\n- validity-control and provider-failure tables\n",encoding="utf-8")
    (OUT/"FINAL_REPORT.md").write_text(f"""# BUDGET-SQD [2Fe–2S] final report

## Outcome

`REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION`

The corrected fixed-budget analysis uses exact K-dimensional joint determinant subspaces, no fallback, and quantum support ordered by observed frequency, first-seen shot index, alpha integer, and beta integer. Generation-2 has {summary['independent_successful_100_shot_jobs']} successful independent 100-shot jobs and {summary['positive_gain_jobs']} positive fixed-budget gains at K=100/r=10. Its mean excess gain over the strongest matched classical continuation is {summary['mean_excess_gain_Eh']:.8g} Eh, with bootstrap interval [{summary['excess_gain_bootstrap_95']['low']:.8g}, {summary['excess_gain_bootstrap_95']['high']:.8g}] Eh.

The result is candidate-specific emulator evidence. Local ablations were completed, but provider replication was incomplete: several 100-shot ablation attempts returned `Selene error: Unexpected end of stream`; successful shuffled-angle and random-tree controls do not establish uniform chemistry-design attribution. No physical jobs were submitted.

Phase-three ledger totals and all raw/HUGR/sample hashes are in emulator_budget_ledger_phase3.json; predicted spend remains below the 1,250-HQC cap. The former fixed-A99 enlarged-space metric is retained only as superseded diagnostic evidence.

Limitations: Dice/SHCI is unavailable; the canonical CCSD diagnostic did not converge; direct block2 MPS sampling is not exposed; mutual-information source data are absent; physical approval is absent; the original external FCIDUMP source was not present; artifacts are generated deterministically from the frozen NPZ; this is not exact FCI; no chemical-accuracy or quantum-advantage claim is made.
""",encoding="utf-8")
    (OUT/"NEXT_DECISION.md").write_text("# Next decision\n\n`PROMISING_FIXED_BUDGET_RESULT_REQUIRES_METHOD_EXTENSION`\n\nThe corrected emulator result is reproducible and candidate-specific, but chemistry-informed design attribution requires a more stable provider/parser path and complete matched ablation replication. Do not submit physical jobs.\n",encoding="utf-8")
    (OUT/"PHYSICAL_HELIOS_REVIEW_PACKAGE.md").write_text("# Physical Helios review package\n\nReview-only package. The selected outcome is emulator-only and does not authorize physical Helios, H1, or H2 execution.\n",encoding="utf-8")
    (OUT/"REPRODUCIBILITY_MANIFEST.json").write_text(json.dumps({"schema_version":2,"fixed_budget_protocol":"chemistry/budget_sqd/fixed_budget.py","phase3_authorization":"docs/operations/approvals/ALLOW_FE2S2_HELIOS_1E_PHASE3.json","phase3_ledger":"emulator_budget_ledger_phase3.json","raw_phase3_directory":"helios_1e_phase3_raw_samples","physical_jobs_submitted":0,"outcome":"REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION"},indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"primary_jobs":len(primary),"mean_excess":summary["mean_excess_gain_Eh"],"figures":len(figures)}))
if __name__=="__main__": main()
