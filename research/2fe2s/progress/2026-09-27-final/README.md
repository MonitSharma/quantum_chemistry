# 2Fe–2S zero-HQC core-oracle gate: final result

**Captured:** 2026-09-27T06:07:55+08:00 (Asia/Singapore)
**Result:** **`NO_GO_CORE_SPLIT`** — all 70 predeclared selected-space points completed; neither frozen core passed the HI-VQE energy gate.

## Decision in brief

The deliberately generous perfect-core-sampler ceiling does not make the core/environment split competitive with the existing HI-VQE reference on 2Fe–2S. Even after selecting up to 1,000 core-FCI configurations and adding an EN-screened CT2 cap of 100,000, the best energies remain about 0.16 Ha above HI-VQE. The split therefore fails its Stage-1 feasibility gate. No quantum provider, emulator, or hardware was used.

| Candidate | Completed | Best selected space | K | Best energy (Eh) | Error vs Phase-B ref (mEh) | Above HI-VQE (mEh) | Solve wall time | Peak RSS | Gate |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| core10 | 35/35 | n=1,000; L1 + EN-CT2 cap 100,000 | 174,261 | -116.444046031834 | 161.563 | 160.636 | 4.50 h | 138.98 GB | **NO-GO** |
| core12 | 35/35 | n=1,000; L1 + EN-CT2 cap 100,000 | 162,648 | -116.445670420953 | 159.939 | 159.012 | 3.56 h | 69.53 GB | **NO-GO** |

Reference energy: `−116.60560912042881 Eh` (independently replayed Phase-B Rayleigh value). HI-VQE threshold: `−116.6046821 Eh`. Stretch target: `−116.60550912042881 Eh`. Errors are E_selected − E_ref; above-HI-VQE values are E_selected − E_HI-VQE.

## What completed

- Stage 0 retained-MPS diagnostics froze core10 and core12 before examining exact core-FCI amplitudes. The true Block2 two-orbital MI/NPDM path failed; the pair statistic is recorded as `number_covariance_proxy`, not mutual information.
- Exact core-FCI calculations and core-to-full Hamiltonian embedding checks completed for both cores. Recorded diagonal/off-diagonal equivalence errors were below `1e−10 Eh`.
- Stage 1 covered 35 points per core over n = 10, 20, 50, 100, 250, 500, 1,000 and L0, L1, and three EN-CT2 caps. All 70 selected-space records in the merged CSV are marked COMPLETE.
- Both frozen cores failed the predeclared environment-closure check (core10 max |n−o| = 0.412881; core12 = 0.267138; tolerance 0.25). Separately, neither selected-space curve reached the HI-VQE comparison threshold.
- The isolated core12 run completed the final point and its external residual calculation. For the best core12 point, the full residual is `0.23411651 Eh` across 53,566,293 external candidates; the projected residual within the selected space is `2.89e−13 Eh`.
- All 35 core10 grid points completed. Its optional external residual was not computed after the user requested stopping once the no-go result was sufficient. This does not change the gate outcome: its best energy misses HI-VQE by 160.636 mEh, and its closure check fails.
- The duplicate main `--all` process was stopped after the isolated core12 result was complete. No oracle process remains active.

## Resources

The final selected spaces contain K=174,261 (core10) and K=162,648 (core12). Solver wall times were 4.50 h and 3.56 h, with peak RSS of 138.98 GB and 69.53 GB. These are per-point timings, not total campaign wall time. The core12 external-residual calculation took 18,711 s (5.20 h). Core10 used 36 physical CPUs (0–35, NUMA nodes 0–1), `OMP_NUM_THREADS=36`, and one MKL/OpenBLAS thread. Core12 used 18 physical CPUs (54–71, NUMA node 3), `OMP_NUM_THREADS=18`, and one MKL/OpenBLAS thread. Both were CPU-only selected-space calculations. The core10 launch used [`run_2fe2s_core_oracle_nohup.sh`](../../../../scripts/run_2fe2s_core_oracle_nohup.sh); core12 ran the same solver with `--core core12` in an isolated worktree under the stated 18-core binding.

## Reproducibility files

- [`completed_points.csv`](completed_points.csv): all 70 complete rows, including energy, residual, runtime, peak RSS, worker counts, and selected-space dimensions.
- [`snapshot.json`](snapshot.json): capture time, input hash, thresholds, counts, and best points.
- [`decision.json`](decision.json): machine-readable final gate and residual caveat.
- [`core12_final_residual.json`](core12_final_residual.json): full residual result for the best core12 point.
- Generator: [`plot_2fe2s_core_oracle_progress.py`](../../../../scripts/analysis/plot_2fe2s_core_oracle_progress.py). The merged plots were generated from the main summary and isolated core12 summary.

## Figures

![Oracle energy error versus n](energy_error_vs_n_core.png)

![Oracle energy error versus selected-space size](energy_error_vs_selected_size.png)

![Completed point count](completed_points.png)
