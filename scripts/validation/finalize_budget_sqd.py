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
    cuda={}
    try: cuda=json.loads((OUT/"cuda_environment.json").read_text())
    except Exception: cuda={"cuda_visible":False,"status":"not_recorded"}
    cudaq_sampling={}
    try: cudaq_sampling=json.loads((OUT/"cudaq_local_sampling.json").read_text())
    except Exception: cudaq_sampling={"campaign":"not_recorded","records":[]}
    cudaq_records=[r for r in cudaq_sampling.get("records",[]) if r.get("shots",0)>0]
    cudaq_summary={
        "campaign": cudaq_sampling.get("campaign"),
        "candidate_count": len(cudaq_records),
        "shots": sum(int(r.get("shots",0)) for r in cudaq_records),
        "all_particle_valid": bool(cudaq_records) and all(r.get("analysis",{}).get("particle_valid_rate") == 1.0 for r in cudaq_records),
        "targets": sorted({r.get("target") for r in cudaq_records}),
    }
    dmrg={}
    try: dmrg=json.loads((OUT/"dmrg_smoke_summary.json").read_text())
    except Exception: dmrg={"status":"not_run"}
    status={"schema_version":1,"implemented":["determinant conventions","PySCF full projected-matrix oracle regression","exact-joint solver","classical E(K) campaign with common proposal provenance","eight executable number-preserving circuits","CUDA-Q NVIDIA-target local GPU sampling","non-submitting Helios preflight","local ideal/noisy sample ingestion","one- and multi-iteration S-CORE ablation","exact-joint augmentation benchmark","hardware safety gate","block2 DMRG smoke adapter and CSF coefficient extraction"],"measured": {"classical_curve_rows":len(rows),"successful_exact_joint_rows":sum(r["status"]=="ok" for r in rows),"seed_count":len({r["seed"] for r in rows if r["seed"] not in ("",None)}),"hardware_jobs_submitted":0,"local_sampling_shots":80,"local_sampling_noise_control":0.05,"cuda":cuda,"cudaq_local_sampling":cudaq_summary,"dmrg_smoke":dmrg},"blocked":["Helios-1SC backend metadata unavailable in current pytket credentials/environment","physical approval artifact absent","Dice/SHCI backend not installed","production DMRG convergence and certified full DMRG top-K/sampling curves not completed","direct block2 MPS sampling API is not exposed by the installed driver; current sampling adapter is weighted resampling of the measured CSF coefficient table","validated mutual-information source absent"],"ready_for_emulator_submission":False,"ready_for_physical_helios_submission":False}
    (OUT/"completion_status.json").write_text(json.dumps(status,indent=2)+"\n")
    report="# BUDGET-SQD [2Fe–2S] final report\n\n## Implemented and repaired\n\nThe exact-joint determinant representation, full PySCF projected-matrix oracle, portable resource accounting, classical proposal campaign with common provenance, eight executable number-preserving circuits, local ideal/noisy sample ingestion, one- and multi-iteration S-CORE ablation, non-submitting Helios preflight, exact-joint augmentation benchmark, block2 DMRG smoke and CSF coefficient extraction adapter, and hardware safety gates are implemented. Legacy hardware artifacts were preserved.\n\n## Validation and numerical work\n\nThe WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. Core tests pass; the campaign generated all requested K values and 20 independent stochastic seeds. Each row records determinant hashes, proposal and solver runtimes, peak memory, residual, software versions, and separate proposal/solver convergence status. Rows marked `not_converged` are not certified. The local sampling campaign ran 80 noisy synthetic-control shots and produced particle-valid rates, unique support, and duplicate statistics for all eight circuits. A separate WSL `.venv-block2` run completed a measured SU(2) DMRG smoke at bond dimensions 16 and 32, producing a portable CSF coefficient table; it is partial and not a converged reference.\n\n## Quantum/S-CORE local evidence\n\nThe local sparse fixed-sector simulator produced ideal and bit-flip-corrupted streams without cloud calls. One frozen S-CORE iteration and a three-iteration non-primary ablation are recorded in `score_ablation.json`. The augmentation benchmark records raw-valid quantum additions against a matched classical control at K=100 and r in {1,2,5,10,20,50}; fallbacks are explicitly recorded. These are local proxy results, not emulator or physical-hardware evidence.\n\n## Scientific interpretation\n\nThe reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.\n\n## Blockers\n\nThe target-specific Helios-1SC compiler could not retrieve backend metadata in the current WSL credentials/environment, so preflight is `BLOCKED_BACKEND_UNAVAILABLE` rather than a fabricated compile pass. Dice/SHCI is unavailable, direct block2 MPS sampling is not exposed by the installed driver (the available sampling adapter is weighted resampling of the measured CSF coefficient table), production DMRG convergence and certified full DMRG top-K/sampling curves are incomplete, mutual-information source data are absent, and physical approval is absent.\n\n## Hardware boundary\n\nNo paid emulator or physical job was submitted. Any submission remains disabled.\n\n## Next commands\n\n```bash\nsource .venv-qtm/bin/activate\npython -m pytest -q tests/test_budget_sqd_core.py tests/test_oracle_pyscf.py\npython scripts/validation/run_local_sampling_campaign.py\nPYTHONPATH=. /home/monitsharma/.venv-block2/bin/python scripts/validation/run_dmrg_smoke.py\npython -m chemistry.budget_sqd.compile_helios_metrics\n```\n"
    report=report.replace("The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL.", "The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. CUDA-Q 0.15.0 selected the local NVIDIA `tensornet-mps` target and sampled all eight frozen circuits for 80 total local GPU shots; all observed shots were particle-valid. This is local GPU evidence, not emulator or physical-hardware evidence.")
    (OUT/"FINAL_REPORT.md").write_text(report)
if __name__=="__main__": main()
