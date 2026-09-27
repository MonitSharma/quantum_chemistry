#!/usr/bin/env python3
from __future__ import annotations
import csv, json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"results/afqmc_q2_2fe2s"; CONV=OUT/"convergence"; DOC=ROOT/"research/2fe2s/sqd_afqmc"
PARENT_E=-116.40646902003664
HAM_SHA="60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
def read(p): return json.loads(p.read_text())
def mEh(x): return 1000*x
timestep=read(CONV/"timestep_summary.json"); walkers=read(CONV/"walker_summary.json")
tau10=read(CONV/"equilibration_tau10_equilibration.json"); tau20=read(CONV/"equilibration_tau20_equilibration.json")
quality=list(csv.DictReader((OUT/"trial_quality.csv").open()))
parity=read(OUT/"validation/trial_parity.json"); chol=read(OUT/"validation/cholesky.json")
software=read(OUT/"software_provenance.json")
stages=("convergence_timestep","equilibration_tau10","equilibration_tau20","convergence_walkers")
runs_by={s:[read(p) for p in (OUT/s).rglob("completed.json")] for s in stages}
all_runs=[r for rs in runs_by.values() for r in rs]
wall_by={s:sum(r["wall_seconds"] for r in rs) for s,rs in runs_by.items()}
peak_rss=max(r.get("peak_rss_bytes",0) for r in all_runs)
bindings=Counter((tuple(r.get("cpu_affinity",[])),r.get("numa_binding")) for r in all_runs)

with (OUT/"afqmc_results.csv").open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=["family","K","status","E_AFQMC_Eh","statistical_SE_Eh","phaseless_bias_Eh","reason"],lineterminator="\n"); w.writeheader()
 for fam,ks in (("reoptimized_topK",(1,10,50,100,250,500,1000)),("truncated_parent",(10,100,500,1000))):
  for k in ks: w.writerow({"family":fam,"K":k,"status":"NOT_RUN_Q2C_NO_GO","reason":"No stable frozen production protocol; exploratory estimates are drifting."})
with (OUT/"threshold_summary.csv").open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=["absolute_bias_threshold_mEh","minimum_K","status","reason"],lineterminator="\n"); w.writeheader()
 for t in (2.0,1.0,0.5,0.2):
  w.writerow({"absolute_bias_threshold_mEh":t,"minimum_K":"","status":"NOT_ASSESSABLE_Q2C_NO_GO","reason":"No validated production AFQMC bias estimates; post-hoc reference comparison not performed."})
resource={"completed_exploratory_runs":len(all_runs),"aggregated_single_process_wall_core_hours":sum(wall_by.values())/3600,
 "wall_seconds_by_stage":wall_by,"peak_rss_bytes":peak_rss,"peak_rss_GiB":peak_rss/1024**3,
 "mpi_ranks":sorted(set(r.get("mpi_ranks",1) for r in all_runs)),
 "openmp_threads":sorted(set(r.get("env",{}).get("OMP_NUM_THREADS") for r in all_runs)),
 "gpu_used":False,"cpu_affinity_and_binding_counts":[{"cpu_affinity":list(k[0]),"numa_binding":k[1],"run_count":v} for k,v in bindings.items()],
 "binding_caveat":"Five earliest timestep runs record CPU affinity [0] but lack a numactl memory-policy field. Subsequent stages record explicit CPU and NUMA binding; no strict memory binding is inferred for those five.",
 "native_ipie_checkpoint":"Unavailable in this driver; restart only at family/K/dt/walker/seed unit boundaries."}
(OUT/"resource_summary.json").write_text(json.dumps(resource,indent=2,sort_keys=True)+"\n")
summary={"milestone":"Q2 classical ph-AFQMC compact-trial calibration","starting_branch":"2fe2s","starting_commit":"1a0c3d4744ff6cfeb948f1f0eec0a7efbceb8f39","status":"AFQMC_CALIBRATION_NO_GO",
 "decision":"Q2-C failed: no timestep/equilibration combination met the internal stability gate in bounded exploratory scans.",
 "q2_a_hamiltonian_parity":"PASS","q2_b_trial_parity":"PASS","q2_c_afqmc_stability":"FAIL","q2_d_production_protocol":"NOT_FROZEN",
 "hamiltonian_sha256":HAM_SHA,"sector":{"spatial_orbitals":20,"spin_orbitals":40,"nalpha":15,"nbeta":15},
 "ipie":{"version":software["ipie_version"],"source_tree_sha256":software["ipie_source_tree_sha256"]},
 "factorization":{"nchol":chol.get("nchol"),"reconstruction_max_abs":chol.get("reconstruction_max_abs"),"reconstruction_frobenius":chol.get("reconstruction_frobenius")},
 "trial_parity":{"entries":len(parity["entries"]),"max_abs_difference_Eh":max(x["absolute_difference_Eh"] for x in parity["entries"])},
 "selected_exploratory_walker_count":walkers["decision"]["minimum_walker_count_meeting_neighbor_stability"],
 "timestep_decision":timestep["decision"]["status"],"equilibration_tau10":tau10["status"],"equilibration_tau20":tau20["status"],
 "reference_energy_read":False,"production_curve_run":False,"thresholds_assessable":False,
 "tests":{"status":"PASS","passed":51,"failed":0,"wall_seconds":104.19,"command":"pytest -q tests/test_afqmc_q2_bridge.py tests/test_fulqrum_bridge.py tests/test_dynamic_sci.py tests/test_slater_condon_random.py"},
 "q3_recommendation":"Do not proceed to quantum trial generation; no validated AFQMC baseline or determinant-count target exists.","exploratory_resources":resource}
(OUT/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")

rrows=sorted((r for r in quality if r["family"]=="reoptimized_topK"),key=lambda r:int(r["K"]))
trows=sorted((r for r in quality if r["family"]=="truncated_parent"),key=lambda r:int(r["K"]))
lines=["# 2Fe–2S Q2: classical ph-AFQMC compact-trial calibration","",
"**Decision: AFQMC_CALIBRATION_NO_GO.** Hamiltonian and trial representation parity pass. The exploratory AFQMC estimates did not pass the predeclared equilibration gate, so no production protocol was frozen, no trial-size AFQMC bias curve was measured, and Q3 is not recommended.","",
"## Scope and safeguards","",
"This milestone used CPU-only ipie phaseless AFQMC on the existing frozen CAS(30e,20o), 15α/15β Hamiltonian. The original Hamiltonian, orbital order, and integrals were reused. No QPU, cloud quantum service, emulator, VQE, SQD circuit, or simulated quantum samples were used. No Phase-B/full-CAS wavefunction or reference-state information was used to build or tune trials.","",
f"- Hamiltonian SHA256: {HAM_SHA}.","- Active space: 20 spatial / 40 spin orbitals; (15,15); ecore=0; original spatial ordering retained.",
"- Starting branch/commit: 2fe2s / 1a0c3d4744ff6cfeb948f1f0eec0a7efbceb8f39; preserved dirty-state summary: start_state.json.",
f"- Parent: deterministic Q1 K=10,000 selected-CI state; energy {PARENT_E:.11f} Eh; residual 2.12e-13 Eh.",
f"- ipie {software['ipie_version']}; source-tree SHA256 {software['ipie_source_tree_sha256']}; Python {software['python']}, NumPy {software['numpy']}, SciPy {software['scipy']}, Numba {software['numba']}.",
"- CPU only; one MPI rank; no mpi4py, system MPI launcher, GPU, or compiled optimized Wick helper was available. Propagation thread and BLAS counts were pinned to one.","",
"## Gates","","### Q2-A — Hamiltonian parity: PASS","",
f"The SHA-verified frozen Hamiltonian was factorized into {chol['nchol']} Cholesky vectors at eigenvalue threshold 1e-11. Reconstruction maximum absolute error was {chol['reconstruction_max_abs']:.3e}; Frobenius error was {chol['reconstruction_frobenius']:.3e}. Deterministic diagonal determinant checks matched the trusted Slater–Condon route within 1e-8 Eh.","",
"### Q2-B — multideterminant trial parity: PASS","",
f"Eleven representative Fulqrum/ipie trial-energy checks passed; largest absolute difference was {max(x['absolute_difference_Eh'] for x in parity['entries']):.3e} Eh. Runtime assertions verified requested and actual determinant counts for trial observables and density/mean-field construction. K=1 occupations were verified as the canonical closed-shell RHF determinant.","",
"### Q2-C — AFQMC stability: FAIL","",
"The internal gate required each K=1 and K=100 seed to show early/late drift no larger than max(0.5 mEh, 2 SE), timestep means to agree with dt=0.0025 under the same uncertainty-aware rule, and longer scans to show a plateau. Timestep means were mutually consistent, but all six K/dt groups failed the within-run drift test. The longer τ≈10 and τ≈20 W=64 scans failed the adjacent-window plateau check for every K/seed group.","",
"| K | dt | Mean (Eh) | Combined SE (mEh) | Seed early/late drift (mEh) | All seeds plateau? |","|---:|---:|---:|---:|---|:---:|"]
for x in sorted(timestep["summaries"],key=lambda r:(r["K"],r["dt"])):
 drift=", ".join(f"{mEh(y['abs_drift_Eh']):.1f}" for y in x["equilibration_drift"])
 lines.append(f"| {x['K']} | {x['dt']:.4g} | {x['mean_Eh']:.9f} | {mEh(x['combined_se_Eh']):.2f} | {drift} | {'yes' if x['equilibrated_all_seeds'] else 'no'} |")
lines += ["","All timestep means agree with dt=0.0025 under the broad statistical consistency test, but agreement of drifting averages is not evidence of equilibrium. Best short-scan combined SE was about 2.48 mEh (K=100, dt=0.0025, 512 walkers), above the 0.5 mEh target.","",
"| Scan | K | Walkers | Seed | Total τ | Last adjacent-window delta (limit) | Plateau |","|---|---:|---:|---:|---:|---:|:---:|"]
for sn,d in (("τ≈10",tau10),("τ≈20",tau20)):
 for r in sorted(d["runs"],key=lambda x:(x["K"],x["seed"])):
  last=r["adjacent_window_differences"][-1]
  lines.append(f"| {sn} | {r['K']} | {r['walkers']} | {r['seed']} | {r['n_blocks']*r['dt']*5:.0f} | {mEh(last['abs_delta_Eh']):.2f} ({mEh(last['tolerance_Eh']):.2f}) mEh | no |")
lines += ["","### Walker population: internally consistent, not accuracy validation","","The matched dt=0.005, τ≈2 scan passed all four neighbor comparisons for K=1 and K=100. The analyzer selected 256 as the smallest count consistent with max(0.5 mEh, 2 combined SE). This is only short-scan population sensitivity; it does not rescue Q2-C.","",
"| K | Walkers | Mean (Eh) | Combined SE (mEh) | Summed run wall (min) |","|---:|---:|---:|---:|---:|"]
for x in sorted(walkers["summaries"],key=lambda r:(r["K"],r["walkers"])):
 lines.append(f"| {x['K']} | {x['walkers']} | {x['mean_Eh']:.9f} | {mEh(x['combined_se_Eh']):.2f} | {x['wall_seconds_sum']/60:.1f} |")
lines += ["","## Classical trial quality (pre-AFQMC)","","These diagnostics are independent of AFQMC energy. Excess energy is relative to the Q1 K=10,000 parent, not an external reference.","",
"| Family | K | Evar (Eh) | Excess vs parent (mEh) | Var(H) (Eh²) | Participation ratio |","|---|---:|---:|---:|---:|---:|"]
for r in rrows+trows:
 lines.append(f"| {r['family']} | {r['K']} | {float(r['E_var_Eh']):.9f} | {mEh(float(r['delta_parent_Eh'])):.2f} | {float(r['variance_Eh2']):.6f} | {float(r['participation_ratio']):.3f} |")
lines += ["","Reoptimization improved variational energy and variance at every matched T point. At K=100 it lowered Evar by 11.30 mEh and variance from 0.08776 to 0.06535 Eh². Without Q2-C, whether that improves the phaseless constraint is unknown.","",
"## Production curve and thresholds","","No production runs were launched. afqmc_results.csv marks each planned point NOT_RUN_Q2C_NO_GO; threshold_summary.csv marks 2.0, 1.0, 0.5, and 0.2 mEh thresholds not assessable. No valid AFQMC bias estimate or monotonicity conclusion exists. The reference energy was not read by Q2 preparation, calibration, or analysis.","",
"## Runtime, memory, and reproducibility","",
f"{len(all_runs)} exploratory runs consumed {sum(wall_by.values())/3600:.2f} aggregate single-process core-hours. Peak recorded RSS was {peak_rss/1024**3:.2f} GiB. Propagation used one pinned physical CPU per run and one MPI rank; no oversubscription was observed. Exact commands, seeds, hashes, environment, and completion records are saved per run. Five earliest timestep records record CPU affinity [0] but omit explicit NUMA memory policy; this metadata limitation is documented in resource_summary.json.","",
"Focused regression suite: 51 passed, 0 failed in 104.19 s, including Q2 bridge, Fulqrum, selected-CI, Slater–Condon, and the walker-gate regression test. Full command and runtime are in validation/focused_tests.json.","",
"ipie did not provide an in-run checkpoint through this driver. Completed family/K/dt/walker/seed units are preserved. Long jobs were detached with nohup, PID, log, and completion markers. Raw HDF5 estimators and transient logs remain on the server and are ignored by Git.","",
"## Q2 and Q3 decision","","**Q2 classification: AFQMC_CALIBRATION_NO_GO.** Conversion and trial representation are validated, but ph-AFQMC calibration is not statistically stable under bounded exploratory resources.","",
"**Q3 recommendation: do not proceed to quantum SQD/CSQD trial generation yet.** There is no defensible classical ph-AFQMC bias curve or minimum-K target. This calibration limitation is not evidence that quantum trial generation cannot work. Reopen Q3 only after an internally stable AFQMC protocol is demonstrated; then require the quantum trial to beat the smallest stable matched classical trial in |mean bias| + 2 SE and report trial/sample preparation cost.","",
"## Reproduction artifacts","","- Protocol gate: research/2fe2s/sqd_afqmc/Q2_AFQMC_PROTOCOL.md.",
"- Analysis and plots: scripts/afqmc_q2/analyze_q2_preflight.py, scripts/afqmc_q2/analyze_q2_equilibration.py, scripts/afqmc_q2/plot_q2_diagnostics.py.",
"- Plots: convergence/trial_quality.png, convergence/equilibration_scan_diagnostic.png, convergence/walker_stability.png.",
"- Machine-readable results: summary.json, resource_summary.json, trial_quality.csv, afqmc_results.csv, threshold_summary.csv."]
(OUT/"REPORT.md").write_text("\n".join(lines)+"\n")

protocol=f"""# Q2 AFQMC protocol status: NOT FROZEN

**Status: Q2-C failed; no production protocol was frozen.**

This records the internal gates and exploratory settings actually tested. It is deliberately not a production protocol. No full trial-size AFQMC curve was run.

## Frozen physical problem

- Hamiltonian SHA256: {HAM_SHA}.
- CAS(30e,20o), 20 spatial / 40 spin orbitals, (15,15), original RHF spatial ordering, ecore=0.
- Classical parent: deterministic Q1 K=10,000 selected-CI state; compact ranking fixed from parent determinant weights.
- ipie {software['ipie_version']}, source-tree SHA256 {software['ipie_source_tree_sha256']}.
- Reference energy was not read for trial construction, setting selection, or stability analysis.

## Internal criteria

1. Hamiltonian conversion, reconstruction, and determinant parity pass.
2. Trial variational energies and loaded determinant counts match Fulqrum and requested K.
3. Each K=1 and K=100 seed passes early/late drift <= max(0.5 mEh, 2 SE).
4. Timestep means agree with dt=0.0025 within max(0.5 mEh, 2 combined SE).
5. Longer scans pass adjacent-window plateau test: discard first estimator block; use 40-block windows; final adjacent-window means agree within max(0.5 mEh, 2 estimated window SE).
6. Walker scan: K=1 and K=100 neighbors agree within max(0.5 mEh, 2 combined SE); choose smallest passing population.
7. Only after 3–6 pass may production settings be frozen and the complete trial-size curve run. Reference bias evaluation is post hoc only.

## Exploratory settings tested

- Timestep: dt 0.01, 0.005, 0.0025; K=1 and 100; 512 walkers; seeds 701–703; τ≈2 per seed.
- Walker count: dt 0.005; K=1 and 100; 256 and 1,024 walkers, 3 seeds; matched 512 data reused from timestep scan.
- Longer equilibration: dt 0.005; K=1 and 100; 64 walkers; seeds 801–803; τ≈10 and τ≈20.
- CPU-only, serial MPI, one physical core per run; BLAS/OpenMP set to one thread. Commands and CPU/NUMA metadata are recorded in each run marker.
- No native ipie in-run checkpoint; completed run units are preserved by family/K/dt/walker/seed.

## Gate outcome

- Q2-A Hamiltonian parity: PASS.
- Q2-B trial representation/parity: PASS.
- Walker neighbor stability: PASS for tested adjacent pairs; smallest short-scan count = 256. This does not establish equilibrium.
- Timestep stability: FAIL. All six K/dt groups fail within-run drift, although timestep means are mutually consistent.
- Longer scans: FAIL. Both τ≈10 and τ≈20 scans fail the final adjacent-window plateau test for every seed/trial group.
- Precision target 0.5 mEh: not achieved; best short-scan multi-seed SE is multiple mEh.
- Q2-C therefore fails; Q2-D was not entered. No timestep, production walker count, equilibration discard, or run-length policy is frozen. Do not interpret exploratory means as production energies; do not compute a bias curve from them.

Bounded exploratory work used {sum(wall_by.values())/3600:.2f} aggregate single-process core-hours; peak RSS {peak_rss/1024**3:.2f} GiB. Further propagation is not part of this Q2 pass without a new resource cap and concrete equilibration strategy.
"""
(DOC/"Q2_AFQMC_PROTOCOL.md").write_text(protocol)
(DOC/"README.md").write_text("""# 2Fe–2S selected-CI and AFQMC research

This directory records classical selected-space research and the subsequent CPU-only ph-AFQMC calibration for the frozen CAS(30e,20o) problem.

- [Fulqrum Q1 protocol](FULQRUM_PROTOCOL.md): frozen inputs, determinant conventions, numerical gates, and execution rules.
- [Fulqrum Q1 benchmark report](../../../results/fulqrum_q1_2fe2s/REPORT.md): solver validation, scaling, backend/thread/NUMA study, and Q2 motivation.
- [Q2 AFQMC protocol status](Q2_AFQMC_PROTOCOL.md): internal gates, tested settings, and why no production protocol was frozen.
- [Q2 AFQMC report](../../../results/afqmc_q2_2fe2s/REPORT.md): parity, trial quality, stability evidence, resource use, and decision.

## Current decision

Q1 validated the classical Fulqrum selected-CI workflow. Q2 validated the Hamiltonian bridge and multideterminant trial representation, but exploratory ph-AFQMC did not reach an internally stable equilibrium in the bounded scans. Q2 is classified **AFQMC_CALIBRATION_NO_GO**. No bias curve, threshold K, or quantum opportunity claim is supported. Q2 did not use a reference energy, QPU, emulator, or simulated quantum samples.
""")
assert timestep["decision"]["status"]!="EQUILIBRATED_AND_STABLE"
assert not any(r["plateau"] for r in tau10["runs"])
assert not any(r["plateau"] for r in tau20["runs"])
print(json.dumps({"status":summary["status"],"runs":len(all_runs),"aggregate_core_hours":sum(wall_by.values())/3600,"peak_rss_GiB":peak_rss/1024**3,"report":str(OUT/"REPORT.md"),"protocol":str(DOC/"Q2_AFQMC_PROTOCOL.md")},indent=2))
