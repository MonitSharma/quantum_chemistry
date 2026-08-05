"""Validate the complete fixed-budget/phase-three scientific package."""
from __future__ import annotations
import csv, json, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.phase3_protocol import HARD_CAP_HQC, TARGET, load_authorization, verify_ancestry
OUT=ROOT/"results"/"budget_sqd_2fe2s"
REQUIRED=["BRANCH_CLEANUP_AUDIT.md","fixed_budget_quantum_reanalysis.json","fixed_budget_quantum_reanalysis.csv","fixed_budget_quantum_reanalysis.md","fixed_budget_pilot_reanalysis.json","fixed_budget_phase2_reanalysis.json","superseded_expanded_space_analysis.json","matched_classical_continuations_v3.json","matched_classical_continuations_v3.csv","matched_classical_continuations_v3.md","classical_fixed_budget_validation.json","independent_job_fixed_budget_statistics.json","independent_job_fixed_budget_statistics.csv","candidate_fixed_budget_summary.json","candidate_fixed_budget_summary.md","leave_one_job_out_analysis.json","circuit_ablation_manifest_v2.json","circuit_ablation_local_results_v2.json","circuit_ablation_emulator_results_v2.json","emulator_validity_control_manifest.json","emulator_validity_control_results.json","invalid_sector_analysis_v2.json","invalid_sector_analysis_v2.csv","support_overlap_analysis_v2.json","support_overlap_analysis_v2.csv","support_stability_summary.md","shot_scaling_analysis_v2.json","shot_scaling_analysis_v2.csv","shot_scaling_analysis_v2.md","emulator_budget_ledger_phase3.json","helios_1e_phase3_jobs.json","final_comparison_table_v3.csv","final_comparison_table_v3.md","CLAIM_LEDGER.md","PAPER_METHODS_DRAFT.tex","PAPER_RESULTS_DRAFT.tex","PAPER_DISCUSSION_DRAFT.tex","PAPER_LIMITATIONS_DRAFT.tex","PAPER_MANUSCRIPT_DRAFT.tex","QUANTINUUM_PROVIDER_ERROR_REPORT.md","PAPER_FIGURE_MANIFEST.md","PAPER_TABLE_MANIFEST.md","REPRODUCIBILITY_MANIFEST.json","PHYSICAL_HELIOS_REVIEW_PACKAGE.md","FINAL_REPORT.md","NEXT_DECISION.md"]
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
JSON_REQUIRED=[n for n in REQUIRED if n.endswith(".json")]
CSV_REQUIRED=[n for n in REQUIRED if n.endswith(".csv")]
def nonempty_rows(name):
    with (OUT/name).open(newline="",encoding="utf-8") as h: return list(csv.DictReader(h))
def main():
    errors=[]
    try: auth=load_authorization(); verify_ancestry()
    except Exception as exc: errors.append(f"authorization: {exc}"); auth={}
    for name in REQUIRED:
        if not (OUT/name).exists(): errors.append(f"missing:{name}")
        elif (OUT/name).stat().st_size == 0: errors.append(f"empty:{name}")
    parsed={}
    for name in JSON_REQUIRED:
        if (OUT/name).exists():
            try: parsed[name]=load(name)
            except Exception as exc: errors.append(f"invalid_json:{name}:{exc}")
    for name in CSV_REQUIRED:
        if (OUT/name).exists():
            try:
                if not nonempty_rows(name): errors.append(f"csv_has_no_data_rows:{name}")
            except Exception as exc: errors.append(f"invalid_csv:{name}:{exc}")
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
        if len(load("matched_classical_continuations_v3.json").get("rows",[])) < 300: errors.append("classical coverage too small")
    q=parsed.get("fixed_budget_quantum_reanalysis.json",{}); qrows=q.get("rows",[])
    if len(qrows)<500 or not any(r.get("primary_valid") for r in qrows): errors.append("quantum artifact lacks substantive rows")
    if len({r.get("candidate_id") for r in qrows})<2 or {int(r.get("K",-1)) for r in qrows}!={100,250,500,1000}: errors.append("quantum coverage incomplete")
    stats=parsed.get("independent_job_fixed_budget_statistics.json",{})
    if len(stats.get("rows",[]))<10: errors.append("independent statistics incomplete")
    validity=parsed.get("emulator_validity_control_results.json",{}); controls=parsed.get("emulator_validity_control_manifest.json",{}).get("controls",[]); vrows=validity.get("rows",[])
    if len(controls)!=4 or len(vrows)<20 or len({r.get("candidate_id") for r in vrows})!=4: errors.append("validity-control coverage incomplete")
    invalid=parsed.get("invalid_sector_analysis_v2.json",{})
    if len(invalid.get("control_summary",[]))<20 or len(invalid.get("deviation_rows",[]))<1000: errors.append("invalid-sector artifact incomplete")
    overlap=parsed.get("support_overlap_analysis_v2.json",{}); orows=overlap.get("rows",[])
    if len(orows)<10: errors.append("support-overlap coverage incomplete")
    if orows and not any(float(r.get("weighted_jaccard_frequency",0))>0 for r in orows if int(r.get("shared_novel_determinants",0))>0): errors.append("weighted overlap is not positive for shared support")
    required_overlap=("shared_excitation_ranks","shared_alpha_transition_classes","shared_beta_transition_classes","shared_spin_sector_transitions","shared_energy_diagnostic")
    if orows and any(k not in orows[0] for k in required_overlap): errors.append("support-overlap stability metrics incomplete")
    jobs=parsed.get("helios_1e_phase3_jobs.json",{}).get("jobs",[])
    if len(jobs)<15 or not any(j.get("status")=="failed" and "Unexpected end of stream" in str(j.get("provider_error")) for j in jobs): errors.append("phase3 job/failure ledger incomplete")
    for name in ("PAPER_METHODS_DRAFT.tex","PAPER_RESULTS_DRAFT.tex","PAPER_DISCUSSION_DRAFT.tex","PAPER_LIMITATIONS_DRAFT.tex"):
        if (OUT/name).exists() and len((OUT/name).read_text(encoding="utf-8"))<1500: errors.append(f"paper section too short:{name}")
    if (OUT/"PAPER_MANUSCRIPT_DRAFT.tex").exists() and len((OUT/"PAPER_MANUSCRIPT_DRAFT.tex").read_text(encoding="utf-8"))<10000: errors.append("full manuscript too short")
    if (OUT/"PAPER_RESULTS_DRAFT.tex").exists():
        text=(OUT/"PAPER_RESULTS_DRAFT.tex").read_text(encoding="utf-8")
        for phrase in ("weighted Jaccard","provider","100-shot","table"):
            if phrase not in text: errors.append(f"paper results missing:{phrase}")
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
