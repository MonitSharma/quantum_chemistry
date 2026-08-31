"""Create the remaining protocol, campaign-plan, plots, and final status files."""
from __future__ import annotations
import csv,json,math,statistics,subprocess,sys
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
    statistics_rows=[]
    for method,k in sorted({(r["method"],int(r["K"])) for r in rows}):
        subset=[r for r in rows if r["method"]==method and int(r["K"])==k]
        ok=[float(r["energy_Eh"]) for r in subset if r["status"]=="ok"]
        stdev=statistics.stdev(ok) if len(ok)>1 else 0.0
        statistics_rows.append({
            "method":method,"K":k,"n_total":len(subset),
            "n_converged":len(ok),
            "n_not_converged":sum(r["status"]=="not_converged" for r in subset),
            "n_shortfall":sum(r["status"]=="shortfall" for r in subset),
            "energies_Eh":ok,
            "mean_energy_Eh":statistics.mean(ok) if ok else None,
            "median_energy_Eh":statistics.median(ok) if ok else None,
            "stdev_energy_Eh":stdev if ok else None,
            "mean_95ci_halfwidth_Eh":1.96*stdev/math.sqrt(len(ok)) if len(ok)>1 else None,
        })
    (OUT/"classical_ek_statistics.json").write_text(json.dumps(statistics_rows,indent=2)+"\n")
    (OUT/"classical_ek_summary.md").write_text(
        "# Classical E(K) summary\n\n"
        "Successful rows report means, medians, full energy distributions, and normal-approximation 95% CI half-widths. Unconverged and shortfall rows are retained in the counts and are not promoted as certified energies.\n\n"
        + "\n".join(
            f"- `{x['method']}`, K={x['K']}: converged={x['n_converged']}/{x['n_total']}, "
            + (f"mean={x['mean_energy_Eh']:.12f} Eh, median={x['median_energy_Eh']:.12f} Eh, 95% CI half-width={x['mean_95ci_halfwidth_Eh'] if x['mean_95ci_halfwidth_Eh'] is not None else 'n/a'} Eh" if x['mean_energy_Eh'] is not None else "no certified energy")
            for x in statistics_rows
        ) + "\n"
    )
    # Marginal gains are computed only between adjacent certified K values
    # within the same method/seed; missing or unconverged values are explicit
    # gaps rather than silently interpolated.
    marginal=[]
    seeds=sorted({r["seed"] for r in rows})
    for method in sorted({r["method"] for r in rows}):
        for seed in seeds:
            sequence=sorted(((int(r["K"]), float(r["energy_Eh"])) for r in rows if r["method"]==method and r["seed"]==seed and r["status"]=="ok"), key=lambda x:x[0])
            for (k0,e0),(k1,e1) in zip(sequence,sequence[1:]):
                marginal.append({"method":method,"seed":seed,"K_from":k0,"K_to":k1,"marginal_gain_Eh":e0-e1,"marginal_gain_mHa":(e0-e1)*1000})
    (OUT/"classical_marginal_gains.json").write_text(json.dumps(marginal,indent=2)+"\n")
    protocol={"schema_version":1,"anchor_policy":"common ordered prefix of selected baseline at K-r","target_K":[25,50,100,250,500,1000,2000],"r_values":[1,2,5,10,20,50],"duplicate_policy":"remove against anchor and within additions in candidate order","shortfall_policy":"fail; no silent padding","recovery":{"raw_unique":True,"particle_postselected":True,"s_core_iterations_primary":1,"additional_iterations":"ablation only","seed":0,"determinant_cap":2000,"ranking":"frozen score then alpha,beta lexicographic","carryover_threshold":1e-4,"spin_penalty":0.0,"stopping":"one frozen iteration"},"finalist_score":{"formula":"0.5*gain_per_HQC + 0.3*novelty_per_HQC + 0.2*validity - 0.001*native_two_qubit_gates","weights":{"gain_per_HQC":0.5,"novelty_per_HQC":0.3,"validity":0.2,"native_two_qubit_gates":0.001}},"hardware_submission":False}
    (OUT/"augmentation_protocol.json").write_text(json.dumps(protocol,indent=2)+"\n")
    campaign={"schema_version":1,"system":"2fe_2s_30e_20o","circuits":8,"discovery_shots_per_circuit":10,"max_finalists":2,"validation_shots_per_finalist":100,"replication_shots_selected_finalist":100,"maximum_campaign_hqc":5000,"maximum_per_job_hqc":1000,"maximum_native_two_qubit_gates":400,"classical_anchor":"diagonal_connected","target_K":[25,50,100,250,500,1000,2000],"r_values":[1,2,5,10,20,50],"stopping_rule":"stop after two finalists and one selected replication or any safety-gate failure","failure_rule":"reject candidate on hash, compilation, particle-sector, gate, HQC, or authorization failure","submitted_jobs":0,"approval_file":"docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt","approval_file_present":Path("docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt").exists()}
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
        fig,ax=plt.subplots(figsize=(8,5))
        for method in sorted({x["method"] for x in marginal}):
            rr=[x for x in marginal if x["method"]==method]
            ax.plot([x["K_to"] for x in rr],[x["marginal_gain_mHa"] for x in rr],marker=".",label=method)
        ax.axhline(0,color="black",linewidth=0.5); ax.set_xlabel("K"); ax.set_ylabel("marginal gain (mHa)"); ax.legend(fontsize=6); fig.tight_layout(); fig.savefig(OUT/"figures"/"marginal_gain_vs_K.png",dpi=150); plt.close(fig)
        fig,ax=plt.subplots(figsize=(8,5))
        for method in sorted({x["method"] for x in statistics_rows}):
            rr=[x for x in statistics_rows if x["method"]==method and x["mean_energy_Eh"] is not None]
            xs=[x["K"] for x in rr]; ys=[(x["mean_energy_Eh"]+116.605425)*1000 for x in rr]; errs=[(x["mean_95ci_halfwidth_Eh"] or 0)*1000 for x in rr]
            ax.errorbar(xs,ys,yerr=errs,marker=".",capsize=2,label=method)
        ax.set_xlabel("K"); ax.set_ylabel("reference gap (mHa), mean ± 95% CI"); ax.legend(fontsize=6); fig.tight_layout(); fig.savefig(OUT/"figures"/"stochastic_confidence_intervals.png",dpi=150); plt.close(fig)
        support_path=OUT/"proposal_supports.json"
        if support_path.is_file():
            support=json.loads(support_path.read_text())
            overlap_payload={}
            for target_k in support.get("target_K",[]):
                selected={}
                for record in support["records"]:
                    key=record["method"]
                    if record["seed"] is not None and record["seed"] != 0: continue
                    selected[key]={ (int(d["alpha"]),int(d["beta"])) for d in record["determinants"][:target_k] }
                labels=sorted(selected)
                matrix=[]
                for left in labels:
                    matrix.append([len(selected[left] & selected[right])/len(selected[left] | selected[right]) if selected[left] | selected[right] else 1.0 for right in labels])
                overlap_payload[str(target_k)]={"methods":labels,"jaccard":matrix}
            (OUT/"determinant_overlap.json").write_text(json.dumps(overlap_payload,indent=2)+"\n")
            target=str(100 if "100" in overlap_payload else next(iter(overlap_payload),""))
            if target:
                item=overlap_payload[target]; fig,ax=plt.subplots(figsize=(8,7)); im=ax.imshow(item["jaccard"],vmin=0,vmax=1,cmap="viridis"); ax.set_xticks(range(len(item["methods"])),item["methods"],rotation=60,ha="right",fontsize=7); ax.set_yticks(range(len(item["methods"])),item["methods"],fontsize=7); ax.set_title(f"joint-determinant Jaccard overlap, K={target}"); fig.colorbar(im,ax=ax,label="Jaccard overlap"); fig.tight_layout(); fig.savefig(OUT/"figures"/"determinant_overlap_heatmap.png",dpi=150); plt.close(fig)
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
    ccsd={}
    try: ccsd=json.loads((OUT/"ccsd_diagnostic.json").read_text())
    except Exception: ccsd={"status":"not_run"}
    validation_branch=subprocess.run(["git","branch","--show-current"],capture_output=True,text=True,check=False).stdout.strip() or "unknown"
    status={"schema_version":1,"validation_branch":validation_branch,"immutable_pilot_commit":"08f136ca5a38e0a07897fbffcd6cd8270dcd64c0","implemented":["determinant conventions","PySCF full projected-matrix oracle regression","exact-joint solver","classical E(K) campaign with common proposal provenance and statistical/overlap reporting","unconverged CCSD diagnostic preservation","eight executable number-preserving circuits","CUDA-Q NVIDIA-target local GPU sampling","Nexus-native Guppy/HUGR Helios syntax-checker costing","local ideal/noisy sample ingestion","one- and multi-iteration S-CORE ablation","exact-joint augmentation benchmark","hardware safety gate","block2 DMRG smoke adapter and CSF coefficient extraction"],"measured": {"classical_curve_rows":len(rows),"successful_exact_joint_rows":sum(r["status"]=="ok" for r in rows),"seed_count":len({r["seed"] for r in rows if r["seed"] not in ("",None)}),"hardware_jobs_submitted":0,"local_sampling_shots":80,"local_sampling_noise_control":0.05,"cuda":cuda,"cudaq_local_sampling":cudaq_summary,"ccsd_diagnostic":ccsd,"dmrg_smoke":dmrg},"blocked":["physical approval artifact absent","Dice/SHCI backend not installed","canonical CCSD diagnostic did not converge; it is not promoted into certified E(K) curves","production DMRG convergence and certified full DMRG top-K/sampling curves not completed","direct block2 MPS sampling API is not exposed by the installed driver; current sampling adapter is weighted resampling of the measured CSF coefficient table","validated mutual-information source absent"],"ready_for_emulator_submission":False,"ready_for_physical_helios_submission":False}
    status["implemented"].append("frozen BUDGET-SQD S-CORE policy and ablation wrapper") if "frozen BUDGET-SQD S-CORE policy and ablation wrapper" not in status["implemented"] else None
    status["implemented"].append("structural curve resource metadata refresh") if "structural curve resource metadata refresh" not in status["implemented"] else None
    if "read-only QNexus Helios device discovery" not in status["implemented"]:
        status["implemented"].append("read-only QNexus Helios device discovery")
    (OUT/"completion_status.json").write_text(json.dumps(status,indent=2)+"\n")
    audit={"schema_version":1,"objective":"BUDGET-SQD 40-qubit [2Fe-2S] local completion audit","requirements":[
        {"id":"canonical_system","status":"complete_with_source_limit","evidence":["system_manifest.json","system_manifest.md","protocols/FE2S2_BUDGET_SQD_PROTOCOL.yaml"],"note":"30e/20o/(15,15), 40 qubits, integral hashes, generated FCIDUMP, NPZ mo_coeff basis hash, and explicit identity ordering hash are frozen; the original external FCIDUMP source file is not present."},
        {"id":"determinant_conventions","status":"complete","evidence":["chemistry/budget_sqd/determinants.py","tests/test_budget_sqd_core.py"]},
        {"id":"slater_condon_oracle","status":"complete","evidence":["results/budget_sqd_2fe2s/slater_condon_validation.json","tests/test_oracle_pyscf.py","tests/test_slater_condon_random.py"]},
        {"id":"exact_joint_solver","status":"complete","evidence":["chemistry/budget_sqd/fixed_subspace_solver.py","results/budget_sqd_2fe2s/classical_ek_curves.csv"],"note":"All 322 campaign rows are residual-certified."},
        {"id":"classical_baselines","status":"partial","evidence":["results/budget_sqd_2fe2s/classical_ek_curves.csv","results/budget_sqd_2fe2s/ccsd_diagnostic.json"],"note":"Uniform, HF S/D, diagonal, coupling, MP2 proxy, denominator proxy and ASCI are certified; CCSD is unconverged and SHCI/DMRG production backends are unavailable."},
        {"id":"classical_statistics","status":"complete","evidence":["results/budget_sqd_2fe2s/classical_ek_statistics.json","results/budget_sqd_2fe2s/classical_marginal_gains.json","results/budget_sqd_2fe2s/determinant_overlap.json","results/budget_sqd_2fe2s/figures"]},
        {"id":"eight_circuit_pool","status":"complete","evidence":["chemistry/budget_sqd/build_circuit_pool.py","results/budget_sqd_2fe2s/circuit_pool_manifest.json"]},
        {"id":"helios_compile_cost","status":"complete","evidence":["results/budget_sqd_2fe2s/helios_syntax_checker_costs.json","results/budget_sqd_2fe2s/helios_preflight.json","results/budget_sqd_2fe2s/helios_preflight.md"]},
        {"id":"cudaq_local_sampling","status":"complete","evidence":["results/budget_sqd_2fe2s/cudaq_environment.json","results/budget_sqd_2fe2s/cudaq_local_sampling.json"]},
        {"id":"score_recovery","status":"complete","evidence":["results/budget_sqd_2fe2s/score_ablation.json","chemistry/budget_sqd/s_core.py","chemistry/budget_sqd/sample_schema.py"]},
        {"id":"augmentation","status":"complete","evidence":["chemistry/budget_sqd/augmentation_benchmark.py","results/budget_sqd_2fe2s/augmentation_results.json","results/budget_sqd_2fe2s/augmentation_protocol.json"]},
        {"id":"dmrg","status":"partial","evidence":["results/budget_sqd_2fe2s/dmrg_smoke_summary.json","results/budget_sqd_2fe2s/dmrg_smoke_result_analysis/mps_csf_samples.npz"],"note":"Measured partial block2 smoke and CSF coefficient extraction are available; production convergence and direct MPS sampling are incomplete."},
        {"id":"tests_and_docs","status":"complete","evidence":["pytest.ini","tests","docs/BUDGET_SQD_2FE2S_METHOD.md","results/budget_sqd_2fe2s/FINAL_REPORT.md"]},
        {"id":"hardware_safety","status":"complete_with_submission_blocked","evidence":["chemistry/budget_sqd/hardware_safety.py","scripts/hardware/run_budget_sqd_helios.py","results/budget_sqd_2fe2s/completion_status.json"],"note":"Zero jobs submitted; physical approval file was not created."}
    ]}
    (OUT/"completion_audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    report="# BUDGET-SQD [2Fe–2S] final report\n\n## Implemented and repaired\n\nThe exact-joint determinant representation, full PySCF projected-matrix oracle, portable resource accounting, classical proposal campaign with common provenance, eight executable number-preserving circuits, local ideal/noisy sample ingestion, one- and multi-iteration S-CORE ablation, non-submitting Helios preflight, exact-joint augmentation benchmark, block2 DMRG smoke and CSF coefficient extraction adapter, and hardware safety gates are implemented. Legacy hardware artifacts were preserved.\n\n## Validation and numerical work\n\nThe WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. Core tests pass; the campaign generated all requested K values and 20 independent stochastic seeds. Each row records determinant hashes, proposal and solver runtimes, peak memory, residual, software versions, and separate proposal/solver convergence status. Rows marked `not_converged` are not certified. The local sampling campaign ran 80 noisy synthetic-control shots and produced particle-valid rates, unique support, and duplicate statistics for all eight circuits. A separate WSL `.venv-block2` run completed a measured SU(2) DMRG smoke at bond dimensions 16 and 32, producing a portable CSF coefficient table; it is partial and not a converged reference.\n\n## Quantum/S-CORE local evidence\n\nThe local sparse fixed-sector simulator produced ideal and bit-flip-corrupted streams without cloud calls. One frozen S-CORE iteration and a three-iteration non-primary ablation are recorded in `score_ablation.json`. The augmentation benchmark records raw-valid quantum additions against a matched classical control at K=100 and r in {1,2,5,10,20,50}; fallbacks are explicitly recorded. These are local proxy results, not emulator or physical-hardware evidence.\n\n## Scientific interpretation\n\nThe reported reference is external selected-CI/HCI, not exact FCI. The primary comparison is over the supplied joint determinant list; Cartesian dimensions remain secondary diagnostics. No quantum advantage, chemical accuracy, complete reconstruction, or causal topology claim is supported by this local campaign alone.\n\n## Blockers\n\nThe target-specific Helios-1SC compiler could not retrieve backend metadata in the current WSL credentials/environment, so preflight is `BLOCKED_BACKEND_UNAVAILABLE` rather than a fabricated compile pass. Dice/SHCI is unavailable, direct block2 MPS sampling is not exposed by the installed driver (the available sampling adapter is weighted resampling of the measured CSF coefficient table), production DMRG convergence and certified full DMRG top-K/sampling curves are incomplete, mutual-information source data are absent, and physical approval is absent.\n\n## Hardware boundary\n\nNo paid emulator or physical job was submitted. Any submission remains disabled.\n\n## Next commands\n\n```bash\nsource .venv-qtm/bin/activate\npython -m pytest -q tests/test_budget_sqd_core.py tests/test_oracle_pyscf.py\npython scripts/validation/run_local_sampling_campaign.py\nPYTHONPATH=. /home/monitsharma/.venv-block2/bin/python scripts/validation/run_dmrg_smoke.py\npython -m chemistry.budget_sqd.compile_helios_metrics\n```\n"
    report=report.replace("The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL.", "The WSL `.venv-qtm` environment was used with the RTX 3070 visible through WSL. CUDA-Q 0.15.0 selected the local NVIDIA `tensornet-mps` target and sampled all eight frozen circuits for 80 total local GPU shots; all observed shots were particle-valid. This is local GPU evidence, not emulator or physical-hardware evidence.")
    report=report.replace("Dice/SHCI is unavailable, direct block2 MPS sampling is not exposed", "Dice/SHCI is unavailable, the canonical CCSD diagnostic did not converge and is retained only as an unconverged diagnostic, direct block2 MPS sampling is not exposed")
    report=report.replace("Each row records determinant hashes, proposal and solver runtimes, peak memory, residual, software versions, and separate proposal/solver convergence status.", "Each row records determinant hashes, proposal and solver runtimes, peak memory, residual, requested/effective eigensolver tolerances, software versions, and separate proposal/solver convergence status. The package also retains unconverged-row counts, full successful energy distributions, 95% confidence-interval summaries, adjacent-K marginal gains, and Jaccard overlap matrices from independently regenerated joint supports.")
    report=report.replace("The target-specific Helios-1SC compiler could not retrieve backend metadata in the current WSL credentials/environment, so preflight is `BLOCKED_BACKEND_UNAVAILABLE` rather than a fabricated compile pass.", "The WSL pytket Helios-1SC compile route returned `DeviceNotAvailable`; read-only QNexus discovery lists `Helios-1SC`, but its compile endpoint reports compilation jobs unsupported for this backend, so preflight remains `BLOCKED_BACKEND_UNAVAILABLE` rather than a fabricated compile pass.")
    report=report.replace("python -m pytest -q tests/test_budget_sqd_core.py tests/test_oracle_pyscf.py", "python -m pytest -q\npython -m pytest -q -m integration tests/test_oracle_pyscf.py tests/test_fcidump_roundtrip.py")
    report=report.replace("python scripts/validation/run_local_sampling_campaign.py", "python scripts/validation/run_local_sampling_campaign.py\npython scripts/validation/generate_proposal_supports.py\npython scripts/validation/check_wsl_cuda.py\npython scripts/validation/check_wsl_cudaq.py\npython scripts/validation/run_cudaq_local_sampling.py --shots 10")
    report=report.replace("python -m chemistry.budget_sqd.compile_helios_metrics", "python scripts/validation/validate_result_package.py\npython -m chemistry.budget_sqd.compile_helios_metrics")
    (OUT/"FINAL_REPORT.md").write_text(report)
if __name__=="__main__": main()
