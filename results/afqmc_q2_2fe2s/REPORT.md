# 2Fe–2S Q2: classical ph-AFQMC compact-trial calibration

**Decision: AFQMC_CALIBRATION_NO_GO.** Hamiltonian and trial representation parity pass. The exploratory AFQMC estimates did not pass the predeclared equilibration gate, so no production protocol was frozen, no trial-size AFQMC bias curve was measured, and Q3 is not recommended.

## Scope and safeguards

This milestone used CPU-only ipie phaseless AFQMC on the existing frozen CAS(30e,20o), 15α/15β Hamiltonian. The original Hamiltonian, orbital order, and integrals were reused. No QPU, cloud quantum service, emulator, VQE, SQD circuit, or simulated quantum samples were used. No Phase-B/full-CAS wavefunction or reference-state information was used to build or tune trials.

- Hamiltonian SHA256: 60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba.
- Active space: 20 spatial / 40 spin orbitals; (15,15); ecore=0; original spatial ordering retained.
- Starting branch/commit: 2fe2s / 1a0c3d4744ff6cfeb948f1f0eec0a7efbceb8f39; preserved dirty-state summary: start_state.json.
- Parent: deterministic Q1 K=10,000 selected-CI state; energy -116.40646902004 Eh; residual 2.12e-13 Eh.
- ipie 0.7.1; source-tree SHA256 d424cfff016a83fd3dfe8ad8b516b9bc307a681ca8f27155686f6e8c8ad2a877; Python 3.11.16, NumPy 2.4.6, SciPy 1.17.1, Numba 0.67.0.
- CPU only; one MPI rank; no mpi4py, system MPI launcher, GPU, or compiled optimized Wick helper was available. Propagation thread and BLAS counts were pinned to one.

## Gates

### Q2-A — Hamiltonian parity: PASS

The SHA-verified frozen Hamiltonian was factorized into 210 Cholesky vectors at eigenvalue threshold 1e-11. Reconstruction maximum absolute error was 9.811e-16; Frobenius error was 1.056e-14. Deterministic diagonal determinant checks matched the trusted Slater–Condon route within 1e-8 Eh.

### Q2-B — multideterminant trial parity: PASS

Eleven representative Fulqrum/ipie trial-energy checks passed; largest absolute difference was 1.577e-12 Eh. Runtime assertions verified requested and actual determinant counts for trial observables and density/mean-field construction. K=1 occupations were verified as the canonical closed-shell RHF determinant.

### Q2-C — AFQMC stability: FAIL

The internal gate required each K=1 and K=100 seed to show early/late drift no larger than max(0.5 mEh, 2 SE), timestep means to agree with dt=0.0025 under the same uncertainty-aware rule, and longer scans to show a plateau. Timestep means were mutually consistent, but all six K/dt groups failed the within-run drift test. The longer τ≈10 and τ≈20 W=64 scans failed the adjacent-window plateau check for every K/seed group.

| K | dt | Mean (Eh) | Combined SE (mEh) | Seed early/late drift (mEh) | All seeds plateau? |
|---:|---:|---:|---:|---|:---:|
| 1 | 0.0025 | -116.285778349 | 5.23 | 46.4, 46.7, 52.4 | no |
| 1 | 0.005 | -116.288995854 | 5.78 | 49.3, 57.4, 51.0 | no |
| 1 | 0.01 | -116.287846902 | 5.78 | 58.2, 54.5, 49.5 | no |
| 100 | 0.0025 | -116.363366876 | 2.48 | 24.1, 22.6, 24.8 | no |
| 100 | 0.005 | -116.364046638 | 2.74 | 23.9, 27.7, 23.9 | no |
| 100 | 0.01 | -116.363431956 | 2.71 | 27.1, 25.5, 23.7 | no |

All timestep means agree with dt=0.0025 under the broad statistical consistency test, but agreement of drifting averages is not evidence of equilibrium. Best short-scan combined SE was about 2.48 mEh (K=100, dt=0.0025, 512 walkers), above the 0.5 mEh target.

| Scan | K | Walkers | Seed | Total τ | Last adjacent-window delta (limit) | Plateau |
|---|---:|---:|---:|---:|---:|:---:|
| τ≈10 | 1 | 64 | 801 | 10 | 2.99 (4.32) mEh | no |
| τ≈10 | 1 | 64 | 802 | 10 | 76.61 (12.25) mEh | no |
| τ≈10 | 1 | 64 | 803 | 10 | 14.89 (8.24) mEh | no |
| τ≈10 | 100 | 64 | 801 | 10 | 9.62 (3.48) mEh | no |
| τ≈10 | 100 | 64 | 802 | 10 | 4.58 (4.62) mEh | no |
| τ≈10 | 100 | 64 | 803 | 10 | 10.22 (20.91) mEh | no |
| τ≈20 | 1 | 64 | 801 | 20 | 100.12 (24.08) mEh | no |
| τ≈20 | 1 | 64 | 802 | 20 | 71.52 (11.60) mEh | no |
| τ≈20 | 1 | 64 | 803 | 20 | 0.58 (21.67) mEh | no |
| τ≈20 | 100 | 64 | 801 | 20 | 7.14 (6.46) mEh | no |
| τ≈20 | 100 | 64 | 802 | 20 | 23.94 (4.78) mEh | no |
| τ≈20 | 100 | 64 | 803 | 20 | 55.87 (8.39) mEh | no |

### Walker population: internally consistent, not accuracy validation

The matched dt=0.005, τ≈2 scan passed all four neighbor comparisons for K=1 and K=100. The analyzer selected 256 as the smallest count consistent with max(0.5 mEh, 2 combined SE). This is only short-scan population sensitivity; it does not rescue Q2-C.

| K | Walkers | Mean (Eh) | Combined SE (mEh) | Summed run wall (min) |
|---:|---:|---:|---:|---:|
| 1 | 256 | -116.290758646 | 6.19 | 8.3 |
| 1 | 512 | -116.288995854 | 5.78 | 16.1 |
| 1 | 1024 | -116.289578667 | 5.53 | 31.7 |
| 100 | 256 | -116.365241904 | 2.90 | 10.2 |
| 100 | 512 | -116.364046638 | 2.74 | 19.8 |
| 100 | 1024 | -116.364350803 | 2.61 | 39.0 |

## Classical trial quality (pre-AFQMC)

These diagnostics are independent of AFQMC energy. Excess energy is relative to the Q1 K=10,000 parent, not an external reference.

| Family | K | Evar (Eh) | Excess vs parent (mEh) | Var(H) (Eh²) | Participation ratio |
|---|---:|---:|---:|---:|---:|
| reoptimized_topK | 1 | -116.205816118 | 200.65 | 0.113166 | 1.000 |
| reoptimized_topK | 10 | -116.222203278 | 184.27 | 0.102039 | 1.241 |
| reoptimized_topK | 50 | -116.292974672 | 113.49 | 0.085403 | 1.782 |
| reoptimized_topK | 100 | -116.327708973 | 78.76 | 0.065350 | 2.018 |
| reoptimized_topK | 250 | -116.350900432 | 55.57 | 0.058537 | 2.195 |
| reoptimized_topK | 500 | -116.365622519 | 40.85 | 0.052671 | 2.369 |
| reoptimized_topK | 1000 | -116.380274472 | 26.19 | 0.044717 | 2.686 |
| truncated_parent | 10 | -116.170235721 | 236.23 | 0.210182 | 1.571 |
| truncated_parent | 100 | -116.316410703 | 90.06 | 0.087760 | 2.199 |
| truncated_parent | 500 | -116.362182492 | 44.29 | 0.060646 | 2.535 |
| truncated_parent | 1000 | -116.376953728 | 29.52 | 0.050666 | 2.645 |

Reoptimization improved variational energy and variance at every matched T point. At K=100 it lowered Evar by 11.30 mEh and variance from 0.08776 to 0.06535 Eh². Without Q2-C, whether that improves the phaseless constraint is unknown.

## Production curve and thresholds

No production runs were launched. afqmc_results.csv marks each planned point NOT_RUN_Q2C_NO_GO; threshold_summary.csv marks 2.0, 1.0, 0.5, and 0.2 mEh thresholds not assessable. No valid AFQMC bias estimate or monotonicity conclusion exists. The reference energy was not read by Q2 preparation, calibration, or analysis.

## Runtime, memory, and reproducibility

42 exploratory runs consumed 4.72 aggregate single-process core-hours. Peak recorded RSS was 6.17 GiB. Propagation used one pinned physical CPU per run and one MPI rank; no oversubscription was observed. Exact commands, seeds, hashes, environment, and completion records are saved per run. Five earliest timestep records record CPU affinity [0] but omit explicit NUMA memory policy; this metadata limitation is documented in resource_summary.json.

Focused regression suite: 51 passed, 0 failed in 104.19 s, including Q2 bridge, Fulqrum, selected-CI, Slater–Condon, and the walker-gate regression test. Full command and runtime are in validation/focused_tests.json.

ipie did not provide an in-run checkpoint through this driver. Completed family/K/dt/walker/seed units are preserved. Long jobs were detached with nohup, PID, log, and completion markers. Raw HDF5 estimators and transient logs remain on the server and are ignored by Git.

## Q2 and Q3 decision

**Q2 classification: AFQMC_CALIBRATION_NO_GO.** Conversion and trial representation are validated, but ph-AFQMC calibration is not statistically stable under bounded exploratory resources.

**Q3 recommendation: do not proceed to quantum SQD/CSQD trial generation yet.** There is no defensible classical ph-AFQMC bias curve or minimum-K target. This calibration limitation is not evidence that quantum trial generation cannot work. Reopen Q3 only after an internally stable AFQMC protocol is demonstrated; then require the quantum trial to beat the smallest stable matched classical trial in |mean bias| + 2 SE and report trial/sample preparation cost.

## Reproduction artifacts

- Protocol gate: research/2fe2s/sqd_afqmc/Q2_AFQMC_PROTOCOL.md.
- Analysis and plots: scripts/afqmc_q2/analyze_q2_preflight.py, scripts/afqmc_q2/analyze_q2_equilibration.py, scripts/afqmc_q2/plot_q2_diagnostics.py.
- Plots: convergence/trial_quality.png, convergence/equilibration_scan_diagnostic.png, convergence/walker_stability.png.
- Machine-readable results: summary.json, resource_summary.json, trial_quality.csv, afqmc_results.csv, threshold_summary.csv.
