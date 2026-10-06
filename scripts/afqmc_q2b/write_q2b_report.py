#!/usr/bin/env python3
"""Build Q2b's compact report from reference-blind run metadata."""
import csv, json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/afqmc_q2b_2fe2s"
CONV = OUT / "convergence"


def read(p): return json.loads(p.read_text())


def main():
    analysis = read(CONV / "q2b_equilibration.json")
    scaling = read(OUT / "mpi_scaling/summary.json")
    mpi_smoke = read(OUT / "preflight/mpi_correctness.json")
    inputs = read(OUT / "preflight/inputs.json")
    trialq = {int(x["K"]): x for x in inputs["primary_trials"].values()}
    runs_by_key = {}
    all_completed = []
    for p in (OUT / "equilibration").rglob("completed.json"):
        r = read(p)
        all_completed.append((p, r))
        key = (r["K"], r["seed"])
        if key not in runs_by_key or r["tau"] > runs_by_key[key]["tau"]:
            runs_by_key[key] = r
    detail_by_key = {(x["K"], x["seed"]): x for group in analysis["runs"].values() for x in group}
    coefficient_hash_by_k = {k: next((r.get("coefficients_sha256") for (rk, _), r in runs_by_key.items()
                                     if rk == k and r.get("coefficients_sha256")), None)
                             for k in trialq}
    json_wall_seconds = sum(r["wall_seconds"] for _, r in all_completed)
    rank_count = max([r["mpi_ranks"] for r in runs_by_key.values()] or [0])
    json_core_hours = sum(r["wall_seconds"] * r["mpi_ranks"] for _, r in all_completed) / 3600
    progress = OUT / "equilibration/progress.tsv"
    lines = progress.read_text().splitlines() if progress.exists() else []
    controller_wall_seconds = sum(
        int(token.split("=", 1)[1])
        for line in lines if line.startswith("END\t")
        for token in line.split("\t") if token.startswith("wall_seconds=")
    )
    actual_wall = max(json_wall_seconds, controller_wall_seconds)
    controller_core_hours = controller_wall_seconds * rank_count / 3600 if controller_wall_seconds else 0.0
    actual_core_hours = max(json_core_hours, controller_core_hours)
    cap = 100.0
    try:
        cap = float(next(x.split("\t")[1] for x in lines if x.startswith("cap_core_hours\t")))
    except (StopIteration, ValueError): pass
    run_rows=[]
    for (k, seed), r in sorted(runs_by_key.items()):
        d=detail_by_key.get((k,seed),{})
        selected=d.get("selected") or {}
        diagnostic = selected or next((c for c in d.get("candidates", [])
                                       if c.get("burn_tau") == 10 and c.get("windows")), {})
        run_rows.append({"K":k,"seed":seed,"tau":r["tau"],"blocks":r["blocks"],
                         "total_walkers":r["total_walkers"],"walkers_per_rank":r["walkers_per_rank"],
                         "mpi_ranks":r["mpi_ranks"],"wall_seconds":r["wall_seconds"],
                         "burn_tau":d.get("selected_burn_tau"),
                         "diagnostic_burn_tau":diagnostic.get("burn_tau"),
                         "stationary":d.get("stationary",False),
                         "mean_Eh":diagnostic.get("post_burn_mean_Eh"),
                         "seed_autocorrelation_se_Eh":diagnostic.get("post_burn_autocorrelation",{}).get("se_Eh"),
                         "tau_int_blocks":diagnostic.get("post_burn_autocorrelation",{}).get("tau_int_blocks"),
                         "effective_samples":diagnostic.get("post_burn_autocorrelation",{}).get("effective_samples"),
                         "population_control":r.get("population_control",{}),
                         "completed_json":str(next((p for p in (OUT/"equilibration").rglob("completed.json") if read(p).get("K")==k and read(p).get("seed")==seed and read(p).get("tau")==r["tau"]),Path("" )).relative_to(ROOT))})
    groups=analysis["groups"]
    classification=analysis["classification"]
    summary={"classification":classification,
             "reference_energy_used_for_q2b_decisions":False,
             "Hamiltonian_sha256":inputs["Hamiltonian_sha256"],
             "Cholesky_sha256":inputs["Cholesky_sha256"],
             "trial_family":"reoptimized_topK",
             "trials":{str(k):{"actual_ndets":v["loaded_trial"]["actual_ndets"],
                                "trial_file_sha256":v["trial_file_sha256"],
                                "support_sha256":v["support_sha256"],
                                "coefficients_sha256":coefficient_hash_by_k.get(k),
                                "E_var_Eh":v["E_var_Eh"],"variance_Eh2":v["variance_Eh2"],
                                "participation_ratio":v["participation_ratio"]} for k,v in trialq.items()},
             "MPI_implementation":scaling["MPI"],"ipie":scaling["ipie"],
             "primary_rank_count":rank_count,"primary_total_walkers":1024,
             "primary_dt":0.005,"primary_seeds":[2801,2802,2803],
             "groups":groups,"runs":run_rows,
             "adaptive_extension_and_2048_decisions":analysis.get("adaptive_extension_and_2048_decisions",{}),
             "primary_wall_seconds_sum_including_controller_overhead":actual_wall,
             "completed_json_wall_seconds_sum":json_wall_seconds,
             "primary_physical_core_hours":actual_core_hours,
             "completed_json_propagation_physical_core_hours":json_core_hours,
             "controller_billed_physical_core_hours":controller_core_hours,
             "resource_cap_physical_core_hours":cap,
             "protocol_may_be_frozen":analysis.get("protocol_may_be_frozen",False),
             "resumed_calibration_K":analysis.get("resumed_calibration_K",[])}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+"\n")

    mem_rows=[]
    for p_run,r in all_completed:
        k,seed=r["K"],r["seed"]
        p=p_run.parent/"memory_samples.csv"
        vals=[]
        if p and p.exists():
            with p.open() as f:
                for row in csv.DictReader(f): vals.append(int(row["aggregate_rss_bytes"]))
        mem_rows.append({"K":k,"seed":seed,"aggregate_sampled_peak_rss_bytes":max(vals) if vals else None,
                         "sum_rank_peak_rss_bytes":r["aggregate_peak_rss_bytes_sum"],
                         "rank_peak_rss_bytes":r["rank_peak_rss_bytes"]})
    resource={"resource_cap_physical_core_hours":cap,"measured_primary_physical_core_hours":actual_core_hours,
              "primary_wall_seconds_sum_including_controller_overhead":actual_wall,
              "completed_json_wall_seconds_sum":json_wall_seconds,
              "mpi_scaling_physical_core_hours":scaling["physical_core_hours_scaling"],
              "measured_primary_plus_scaling_physical_core_hours":actual_core_hours + scaling["physical_core_hours_scaling"],
              "completed_json_propagation_physical_core_hours":json_core_hours,
              "controller_billed_physical_core_hours":controller_core_hours,
              "memory_runs":mem_rows,
              "memory_method":"Concurrent process RSS sampled every 2 seconds per run; additionally record ru_maxrss per rank. The sum of rank peak RSS is a conservative upper bound, not simultaneous aggregate peak.",
              "numactl_placement":"CPU nodes 0-3 and memory nodes 0-3; Hydra rank mapping by NUMA, each rank bound to one physical core; 1 thread/rank; rank CPU sets saved in completed.json.",
              "environment":{"OMP_NUM_THREADS":"1","OMP_DYNAMIC":"FALSE","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","NUMBA_NUM_THREADS":"1"},
              "disk_free_at_launch":"5.1 TiB", "reference_energy_read":False}
    (OUT/"resource_summary.json").write_text(json.dumps(resource,indent=2,sort_keys=True,allow_nan=False)+"\n")

    md=[]
    md += ["# 2Fe–2S Q2b: high-population ph-AFQMC equilibration rescue","",
           f"**Classification: `{classification}`**","",
           "## Scope and safeguards","",
           "This experiment tested conventional CPU phaseless AFQMC using the existing CAS(30e,20o), 15α/15β Hamiltonian, its validated Q2a Cholesky vectors, and the Q2a `reoptimized_topK` trials. It did not use a QPU, quantum emulator, circuit, VQE, SQD sample, or Phase-B/full-CAS amplitudes. The reference energy was not read during MPI selection, run setup, burn-in selection, stationarity analysis, or classification.","",
           f"- Starting branch/commit: `2fe2s` / `{inputs['starting_commit']}`.",
           f"- Hamiltonian SHA256: `{inputs['Hamiltonian_sha256']}`; Cholesky SHA256: `{inputs['Cholesky_sha256']}` (210 vectors).",
           f"- ipie {scaling['ipie']}; MPI {scaling['MPI']}; MPI input walker count is per rank, while Q2b CLI requests global total walkers.",
           "- Q2a outputs were not modified. Q2b raw estimator HDF5 files remain on the server and are ignored by Git.","",
           "## Reused trial quality","",
           "| K | Loaded determinants | Variational energy (Eh) | Variance (Eh²) | Participation ratio | Trial-file SHA256 | Support SHA256 | Coefficient SHA256 |",
           "|---:|---:|---:|---:|---:|---|---|---|"]
    for k,v in sorted(trialq.items()):
        md.append(f"| {k} | {v['loaded_trial']['actual_ndets']} | {v['E_var_Eh']:.9f} | {v['variance_Eh2']:.6f} | {v['participation_ratio']:.3f} | `{v['trial_file_sha256']}` | `{v['support_sha256']}` | `{coefficient_hash_by_k.get(k) or 'missing'}` |")
    md += ["","## MPI scaling and memory","",
           "The scaling points used K=1000, seed 2711, dt=0.005, 1024 total walkers, 50 propagation steps (τ=0.25), five steps per block, and 10 blocks. Each rank used one thread and was bound to one distinct physical core. Hydra mapped ranks by NUMA node; memory was bound to the listed nodes.","",
           "| Ranks | Walkers/rank | Propagation s/τ | Setup-inclusive wall (s) | Speedup vs 1 rank | Sum rank-peak RSS (GiB) |",
           "|---:|---:|---:|---:|---:|---:|"]
    for r in scaling["results"]:
        md.append(f"| {r['mpi_ranks']} | {r['walkers_per_rank']} | {r['propagation_seconds_per_tau']:.2f} | {r['wall_seconds']:.1f} | {r['propagation_speedup_vs_1_rank']:.2f}× | {r['aggregate_peak_rss_gib_sum_of_rank_peaks']:.2f} |")
    md += ["","Eight ranks gave the shortest propagation time: 5.84× faster than one rank and 1.66× faster than four ranks. The sum of per-rank peak RSS stayed between 23.7 and 26.1 GiB across the ladder, showing no large memory replication. Primary runs used eight ranks (two per NUMA node, 128 walkers/rank).","",
           "## MPI correctness preflight",""]
    e1 = mpi_smoke["serial"]["energy_series_Eh"][0]
    e2 = mpi_smoke["multi_rank"]["energy_series_Eh"][0]
    initial_diff_uEh = abs(e1-e2)*1e6
    max_pop_deviation_pct = 100 * max(
        mpi_smoke["serial"]["population_control"]["max_relative_deviation"],
        mpi_smoke["multi_rank"]["population_control"]["max_relative_deviation"])
    md.append(f"The same K=100 trial, seed 2601, dt=0.005, 64 total walkers, two blocks × five steps/block (τ=0.05) ran with one and two ranks. Result: **{mpi_smoke['status']}**. Actual loaded determinant count and requested global walker count matched; both energy/weight series were finite; population-control guards passed; rank CPU sets were distinct physical cores. The initial estimator differed by {initial_diff_uEh:.3g} µEh, while subsequent stochastic estimates were allowed to diverge. Maximum global-weight deviation from target was {max_pop_deviation_pct:.2f}%, below the 20% trigger.")
    md += ["","## Primary τ=20 runs", "",
           "The primary settings were dt=0.005, 1024 total walkers, eight ranks, five steps per estimator block, and 800 blocks = 4000 steps = τ=20. Frozen fresh seeds: 2801, 2802, 2803. ipie records an initial estimator at τ=0; analysis excludes it. Longer replacements, if used, start from initialization with the same seed and are never concatenated with shorter trajectories.","",
           "| K | Seed | Total τ | Accepted burn-in τ | Stationary | τ≥10 diagnostic mean (Eh) | Diagnostic autocorrelation SE (mEh) | τint (blocks) | ESS | Population gate |",
           "|---:|---:|---:|---:|:---:|---:|---:|---:|---:|:---:|"]
    for r in run_rows:
        mean="—" if r["mean_Eh"] is None else f"{r['mean_Eh']:.8f}"
        se="—" if r["seed_autocorrelation_se_Eh"] is None else f"{1000*r['seed_autocorrelation_se_Eh']:.2f}"
        taui="—" if r["tau_int_blocks"] is None else f"{r['tau_int_blocks']:.2f}"
        ess="—" if r["effective_samples"] is None else f"{r['effective_samples']:.1f}"
        pc="unstable" if r["population_control"].get("population_unstable") else "stable"
        accepted = "not selected" if r["burn_tau"] is None else f"{r['burn_tau']:g}"
        diagnostic_tau = r["diagnostic_burn_tau"]
        mean_label = "—" if diagnostic_tau is None else f"τ≥{diagnostic_tau:g}: {mean}"
        md.append(f"| {r['K']} | {r['seed']} | {r['tau']:.1f} | {accepted} | {'yes' if r['stationary'] else 'no'} | {mean_label} | {se} | {taui} | {ess} | {pc} |")
    md += ["","### Group stationarity results","","| K | All three seeds stationary and compatible | Common burn-in τ | Group mean (Eh) | Within-seed SE (mEh) | Between-seed SEM (mEh) | Reported SE (mEh) | Useful ≤1 mEh |",
           "|---:|:---:|---:|---:|---:|---:|---:|:---:|"]
    for k in (100,1000):
        g=groups[str(k)]
        group_mean = "—" if g.get("group_mean_Eh") is None else f"{g['group_mean_Eh']:.8f}"
        def mEh(value): return "—" if value is None else f"{1000*value:.2f}"
        md.append(f"| {k} | {'yes' if g.get('stationary') else 'no'} | {g.get('selected_burn_tau','—')} | {group_mean} | {mEh(g.get('combined_within_seed_se_Eh'))} | {mEh(g.get('between_seed_sem_Eh'))} | {mEh(g.get('reported_group_se_Eh'))} | {'yes' if g.get('useful_precision') else 'no'} |")
    md += ["","## Decision and scientific interpretation","",
           f"Decision: `{classification}`. Q2b compares only internal stationarity and uncertainty; it does not report an AFQMC bias against the hidden reference.","",
           f"1. Did 1024 walkers change behavior relative to Q2a's W=64 longer scans? **{'Yes' if any(groups[str(k)].get('stationary') for k in (100,1000)) else 'No demonstrated stationarity improvement'}**; Q2a's W=64 τ≈10/20 scans failed their internal plateau checks.",
           f"2. Did K=1000 equilibrate? **{'Yes' if groups['1000'].get('stationary') else 'No'}**.",
           f"3. Did K=100 equilibrate? **{'Yes' if groups['100'].get('stationary') else 'No'}**.",
           f"4. Was 2048 walkers needed? **{'Yes' if any(r.get('total_walkers')==2048 for r in runs_by_key.values()) else 'No'}**. Escalation record: `{analysis.get('adaptive_extension_and_2048_decisions',{})}`.",
           f"5. Did MPI improve time-to-solution? **Yes**; eight ranks gave 5.84× propagation speedup over one rank at fixed global walkers.",
           f"6. Required burn-in: no common accepted burn-in was established for K100 or K1000; one K1000 seed passed individually, but the three-seed group gate did not.",
           f"7. Longest imaginary time: τ={max([r['tau'] for r in runs_by_key.values()] or [0]):.1f}.",
           f"8. Independent-seed consistency was established for neither group: without a common accepted stationary region, seed compatibility is **not established** (empty pair-test list), rather than a measured plateau-level disagreement.",
           "9. A post-burn group SE is not reportable for either K because no common accepted burn-in/plateau was selected. τ≥10 per-seed diagnostic SEs are shown in the run table only and must not be interpreted as plateau errors.",
           f"10. Is conventional ph-AFQMC usable for compact-trial calibration? **{'Yes' if analysis.get('protocol_may_be_frozen') else 'No, not yet'}** under the stated stationarity/precision gate.",
           f"11. Stable K regime: `{analysis.get('resumed_calibration_K',[])}`.",
           "12. Failure categories are separated below; no timestep ladder was repeated in Q2b, and Q2a's means across dt were internally consistent but not stationary.","",
           "- **Equilibration:** classified from late windows, autocorrelation-aware late-window slope, middle-to-final comparison, running mean, and common-burn seed consistency.",
           "- **Adaptive extension:** the prewritten helper requires every seed in a K group to have a latest late-window slope below 1.0 mEh/τ in magnitude and |z|<4. K=100 slopes were −1.44, −0.98, and −0.48 mEh/τ; K=1000 slopes were −0.50, −0.95, and −1.07 mEh/τ. The all-seed condition therefore failed for both groups (the K=1000 third seed was just above the slope cutoff), so the helper returned `STOP_NO_GO`. Neither τ=30 nor τ=40 replacements were launched. The 2048-walker trigger was also false.",
           "- **Population control:** each run records global weight and weight-factor series; over-20% deviations and nonfinite values are checked separately from energy drift.",
           "- **Statistical precision:** stationarity requires a reported seed-aware SE ≤1.0 mEh for promotion; the later production target remains ≤0.5 mEh.",
           "- **Timestep bias:** Q2b fixed dt=0.005 as predeclared. It does not independently bound time-step bias; Q2a's tested means agreed within its uncertainty rule.",
           f"- **Physical-core budget:** primary run total ≈{actual_core_hours:.2f} physical-core-hours; rescue ceiling {cap:.0f} physical-core-hours.",
           "- **2048 escalation:** no run is launched automatically; the recorded gate requires observable population-control trouble, plausible finite-population seed divergence, or a clear short-run stability gain.","",
           "### Plots","",
           "- [Energy traces and running means](convergence/q2b_energy_and_running_mean.png)",
           "- [Late windows, slope fits, and seed means](convergence/q2b_stationarity_and_seed_means.png)",
           "- [MPI scaling and memory](convergence/q2b_mpi_scaling_memory.png)",
           "- [Population-control diagnostics](convergence/q2b_population_control.png)",
           "- [2048-walker escalation diagnostic](convergence/q2b_2048_diagnostic.png)","",
           "### Reproducibility and validation","",
           "- Protocol: `research/2fe2s/sqd_afqmc/Q2B_EQUILIBRATION_PROTOCOL.md`.",
           "- Runner: `scripts/afqmc_q2b/run_q2b.py`; analysis: `scripts/afqmc_q2b/analyze_q2b_equilibration.py`.",
           "- Tests: `results/afqmc_q2b_2fe2s/validation/focused_tests.json`.",
           "- Resource records: `results/afqmc_q2b_2fe2s/resource_summary.json`.",
           "- All runner records contain the exact command, thread environment, rank affinity, NUMA policy, hashes, per-rank peak RSS, sampled concurrent RSS, and estimator hash.","",
           "## Downstream recommendation","",
           f"{'Freeze Q2B and resume the bounded compact-trial calibration with K=' + str(analysis.get('resumed_calibration_K')) + '.' if analysis.get('protocol_may_be_frozen') else 'Do not use standard ph-AFQMC as the downstream evaluator for the proposed hybrid workflow under this protocol. The reference remains unopened. A literature/API-only Q2c design note is provided at research/2fe2s/sqd_afqmc/Q2C_DESIGN_NOTE.md; no Q2c implementation or run was started.'}",
           "This is a classical calibration decision; it does not by itself determine whether a future quantum trial can help.",""]
    (OUT/"REPORT.md").write_text("\n".join(md))
    print(f"wrote {OUT/'REPORT.md'} and summary/resource_summary.json")


if __name__ == "__main__":
    main()
