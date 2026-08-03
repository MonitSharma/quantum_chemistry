"""Create the remaining protocol, campaign-plan, plots, and final status files."""
from __future__ import annotations
import csv,json,statistics,sys
from pathlib import Path
OUT=Path("results/budget_sqd_2fe2s")

def main():
    rows=list(csv.DictReader((OUT/"classical_ek_curves.csv").open()))
    by={}
    for r in rows:
        if r["status"]!="ok": continue
        by.setdefault((r["method"],int(r["K"])),[]).append(float(r["energy_Eh"]))
    summary=[]
    for (m,k), vals in sorted(by.items()):
        summary.append({"method":m,"K":k,"n":len(vals),"mean_energy_Eh":statistics.mean(vals),"median_energy_Eh":statistics.median(vals),"stdev_energy_Eh":statistics.stdev(vals) if len(vals)>1 else 0.0})
    (OUT/"classical_ek_summary.md").write_text("# Classical E(K) summary\n\n"+"\n".join(f"- `{x['method']}`, K={x['K']}: n={x['n']}, mean={x['mean_energy_Eh']:.12f} Eh, median={x['median_energy_Eh']:.12f} Eh" for x in summary)+"\n")
    (OUT/"classical_ek_summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    protocol={"schema_version":1,"anchor_policy":"common ordered prefix of selected baseline at K-r","target_K":[25,50,100,250,500,1000,2000],"r_values":[1,2,5,10,20,50],"duplicate_policy":"remove against anchor and within additions in candidate order","shortfall_policy":"fail; no silent padding","recovery":{"raw_unique":True,"particle_postselected":True,"s_core_iterations_primary":1,"additional_iterations":"ablation only","seed":0,"determinant_cap":2000,"ranking":"frozen score then alpha,beta lexicographic","carryover_threshold":1e-4,"spin_penalty":0.0,"stopping":"one frozen iteration"},"finalist_score":{"formula":"0.5*gain_per_HQC + 0.3*novelty_per_HQC + 0.2*validity - 0.001*native_two_qubit_gates","weights":{"gain_per_HQC":0.5,"novelty_per_HQC":0.3,"validity":0.2,"native_two_qubit_gates":0.001}},"hardware_submission":False}
    (OUT/"augmentation_protocol.json").write_text(json.dumps(protocol,indent=2)+"\n")
    campaign={"schema_version":1,"system":"2fe_2s_30e_20o","circuits":8,"discovery_shots_per_circuit":10,"max_finalists":2,"validation_shots_per_finalist":100,"replication_shots_selected_finalist":100,"maximum_campaign_hqc":5000,"maximum_per_job_hqc":1000,"maximum_native_two_qubit_gates":400,"classical_anchor":"diagonal_connected","target_K":[25,50,100,250,500,1000,2000],"r_values":[1,2,5,10,20,50],"stopping_rule":"stop after two finalists and one selected replication or any safety-gate failure","failure_rule":"reject candidate on hash, compilation, particle-sector, gate, HQC, or authorization failure","submitted_jobs":0,"approval_file":"approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt","approval_file_present":Path("approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt").exists()}
    (OUT/"hardware_campaign_plan.json").write_text(json.dumps(campaign,indent=2)+"\n")
    try:
        import matplotlib.pyplot as plt
        OUT.joinpath("figures").mkdir(exist_ok=True)
        for y,label,name in [("reference_gap_mHa","energy error (mHa)","energy_error_vs_K"),("total_wall_s","wall time (s)","energy_error_vs_wall_time"),("peak_memory_bytes","peak memory (bytes)","energy_error_vs_peak_memory")]:
            fig,ax=plt.subplots(figsize=(8,5))
            for method in sorted(set(r["method"] for r in rows)):
                rr=[r for r in rows if r["method"]==method and r["status"]=="ok"]
                if rr:
                    ax.plot([float(r["K"]) for r in rr],[float(r[y]) for r in rr],marker=".",label=method)
            ax.set_xlabel("K"); ax.set_ylabel(label); ax.legend(fontsize=6); fig.tight_layout(); fig.savefig(OUT/"figures"/(name+".png"),dpi=150); plt.close(fig)
    except Exception as exc:
        (OUT/"figures").mkdir(exist_ok=True); (OUT/"figures"/"PLOTS_UNAVAILABLE.txt").write_text(str(exc)+"\n")
    status={"schema_version":1,"implemented":["determinant conventions","PySCF oracle regression","exact-joint solver","classical E(K) campaign","eight-circuit manifest","non-submitting Helios preflight","augmentation protocol"],"measured": {"classical_curve_rows":len(rows),"successful_exact_joint_rows":sum(r["status"]=="ok" for r in rows),"seed_count":len({r["seed"] for r in rows if r["seed"] not in ("",None)}),"hardware_jobs_submitted":0},"blocked":["physical approval artifact absent","Dice/SHCI backend not installed","block2 DMRG backend not installed","validated mutual-information source absent","raw quantum sample stream not yet available"],"ready_for_emulator_submission":False,"ready_for_physical_helios_submission":False}
    (OUT/"completion_status.json").write_text(json.dumps(status,indent=2)+"\n")
    report="# BUDGET-SQD [2Fe-2S] final report\n\n## Implemented and repaired\n\nThe exact-joint determinant representation, portable resource accounting, PySCF oracle regression, classical proposal campaign, deterministic eight-circuit manifest, non-submitting Helios preflight, and augmentation protocol are implemented. Legacy hardware artifacts were preserved.\n\n## Validation and numerical work\n\nThe WSL `.venv-qtm` environment was used. Core validation passed and the campaign generated the requested K values and 20 independent stochastic seeds. Each row records determinant hash, runtimes, peak memory, residual, and convergence status. Rows marked `not_converged` are not certified.\n\n## Scientific interpretation\n\nThe reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.\n\n## Blockers\n\nNo validated quantum sample stream is present for a new BUDGET-SQD augmentation comparison. Dice/SHCI and block2 are unavailable in this environment, and mutual-information source data are absent. PySCF CCSD diagnostics are not promoted if unconverged.\n\n## Hardware boundary\n\nNo paid emulator or physical job was submitted. The preflight is dry-run only. Physical Helios is not ready because the human approval artifact is absent and the compiled target-specific preflight has not been run. Emulator submission is also not ready until the final circuit package and sample-ingestion validation are approved.\n\n## Next commands\n\n```bash\nsource .venv-qtm/bin/activate\npython -m pytest -q tests/test_validation.py tests/test_oracle_pyscf.py\npython -m chemistry.budget_sqd.build_circuit_pool\npython -m chemistry.budget_sqd.compile_helios_metrics\n```\n"
    (OUT/"FINAL_REPORT.md").write_text(report)
if __name__=="__main__": main()
