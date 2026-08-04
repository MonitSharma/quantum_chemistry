"""Validate the complete fixed-budget/phase-three scientific package."""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.phase3_protocol import HARD_CAP_HQC, TARGET, load_authorization, verify_ancestry
OUT=ROOT/"results"/"budget_sqd_2fe2s"
REQUIRED=["BRANCH_CLEANUP_AUDIT.md","fixed_budget_quantum_reanalysis.json","fixed_budget_quantum_reanalysis.csv","fixed_budget_quantum_reanalysis.md","fixed_budget_pilot_reanalysis.json","fixed_budget_phase2_reanalysis.json","superseded_expanded_space_analysis.json","matched_classical_continuations_v3.json","matched_classical_continuations_v3.csv","matched_classical_continuations_v3.md","classical_fixed_budget_validation.json","independent_job_fixed_budget_statistics.json","independent_job_fixed_budget_statistics.csv","candidate_fixed_budget_summary.json","candidate_fixed_budget_summary.md","leave_one_job_out_analysis.json","circuit_ablation_manifest_v2.json","circuit_ablation_local_results_v2.json","circuit_ablation_emulator_results_v2.json","emulator_validity_control_manifest.json","emulator_validity_control_results.json","invalid_sector_analysis_v2.json","invalid_sector_analysis_v2.csv","support_overlap_analysis_v2.json","support_overlap_analysis_v2.csv","support_stability_summary.md","shot_scaling_analysis_v2.json","shot_scaling_analysis_v2.csv","shot_scaling_analysis_v2.md","emulator_budget_ledger_phase3.json","helios_1e_phase3_jobs.json","final_comparison_table_v3.csv","final_comparison_table_v3.md","CLAIM_LEDGER.md","PAPER_METHODS_DRAFT.tex","PAPER_RESULTS_DRAFT.tex","PAPER_DISCUSSION_DRAFT.tex","PAPER_LIMITATIONS_DRAFT.tex","PAPER_FIGURE_MANIFEST.md","PAPER_TABLE_MANIFEST.md","REPRODUCIBILITY_MANIFEST.json","PHYSICAL_HELIOS_REVIEW_PACKAGE.md","FINAL_REPORT.md","NEXT_DECISION.md"]
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
def main():
    errors=[]
    try: auth=load_authorization(); verify_ancestry()
    except Exception as exc: errors.append(f"authorization: {exc}"); auth={}
    for name in REQUIRED:
        if not (OUT/name).exists(): errors.append(f"missing:{name}")
    qpath=OUT/"fixed_budget_quantum_reanalysis.json"
    if qpath.exists():
        q=load("fixed_budget_quantum_reanalysis.json")
        for row in q.get("rows",[]):
            if row.get("primary_valid") is True:
                if row.get("anchor_size") != int(row["K"])-int(row["r"]): errors.append("quantum anchor invariant")
                if row.get("returned_r") != row.get("r") or row.get("final_cardinality") != row.get("K"): errors.append("quantum cardinality invariant")
                if row.get("fallback_used") is not False or row.get("support_source_is_explicit") is not True: errors.append("quantum fallback/source invariant")
                if not str(row.get("frequency_ordering","")).startswith("frequency_descending"): errors.append("quantum ordering missing")
    cpath=OUT/"matched_classical_continuations_v3.json"
    if cpath.exists():
        for row in load("matched_classical_continuations_v3.json").get("rows",[]):
            if row.get("status")=="ok" and (int(row.get("anchor_size",-1)) != int(row["K"])-int(row["r"]) or int(row.get("returned_r",-1)) != int(row["r"]) or int(row.get("final_cardinality",-1)) != int(row["K"]) or row.get("fallback_used") is not False): errors.append("classical invariant")
    ledger_path=OUT/"emulator_budget_ledger_phase3.json"
    if ledger_path.exists():
        ledger=load("emulator_budget_ledger_phase3.json")
        if ledger.get("target")!=TARGET or float(ledger.get("cumulative_predicted_hqc",0))>HARD_CAP_HQC: errors.append("phase3 budget/target")
        if ledger.get("physical_jobs_submitted",0)!=0: errors.append("physical job recorded")
        for job in ledger.get("jobs",[]):
            if job.get("target",TARGET)!=TARGET or job.get("status") not in {"completed","failed"}: errors.append("phase3 job target/status")
            if job.get("status")=="completed" and (not job.get("raw_result_sha256") or not job.get("sample_sha256") or not job.get("hugr_sha256")): errors.append("completed job provenance")
    branches=subprocess.run(["git","branch","-r"],capture_output=True,text=True,check=False).stdout.splitlines(); branch_names={line.strip().replace("origin/","") for line in branches if line.strip() and "HEAD ->" not in line}
    if branch_names != {"master","codex/budget-sqd-2fe2s-final-validation"}: errors.append(f"remote branches:{sorted(branch_names)}")
    outcome=(OUT/"FINAL_REPORT.md").read_text(encoding="utf-8") if (OUT/"FINAL_REPORT.md").exists() else ""
    permitted=["REPRODUCIBLE_FIXED_BUDGET_SUPERIORITY_OVER_MATCHED_CLASSICAL_CONTINUATIONS","REPRODUCIBLE_FIXED_BUDGET_GAIN_BUT_CLASSICAL_SUPERIORITY_INCONCLUSIVE","REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION","ENLARGED_SPACE_SIGNAL_NOT_CONFIRMED_UNDER_FIXED_BUDGET","NO_RELIABLE_QUANTUM_DETERMINANT_DISCOVERY_BENEFIT","BLOCKED_BY_PROVIDER_OR_SOFTWARE"]
    if sum(token in outcome for token in permitted)!=1: errors.append("final outcome is not exactly one permitted outcome")
    claim=(OUT/"CLAIM_LEDGER.md").read_text(encoding="utf-8") if (OUT/"CLAIM_LEDGER.md").exists() else ""
    for phrase in ("superseded_by_fixed_budget_reanalysis","provider failures","unsupported"):
        if phrase not in claim: errors.append(f"claim ledger missing:{phrase}")
    result={"schema_version":1,"status":"pass" if not errors else "fail","errors":errors,"required_artifacts":len(REQUIRED),"target":auth.get("target",TARGET)}
    (OUT/"phase3_result_package_validation.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8"); print(json.dumps(result,indent=2)); return 0 if not errors else 1
if __name__=="__main__": raise SystemExit(main())
