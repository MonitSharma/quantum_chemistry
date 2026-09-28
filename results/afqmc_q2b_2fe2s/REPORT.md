# 2Fe–2S Q2b: high-population ph-AFQMC equilibration rescue

**Classification: `Q2B_STANDARD_AFQMC_NO_GO`**

## Scope and safeguards

This experiment tested conventional CPU phaseless AFQMC using the existing CAS(30e,20o), 15α/15β Hamiltonian, its validated Q2a Cholesky vectors, and the Q2a `reoptimized_topK` trials. It did not use a QPU, quantum emulator, circuit, VQE, SQD sample, or Phase-B/full-CAS amplitudes. The reference energy was not read during MPI selection, run setup, burn-in selection, stationarity analysis, or classification.

- Starting branch/commit: `2fe2s` / `32746cbf60ee2229679ac29ed114e1eef98914ec`.
- Hamiltonian SHA256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`; Cholesky SHA256: `3048c3b40ee7571a3c1d98b594a749cdf5bd041766ac10927106767ed8e5e3fb` (210 vectors).
- ipie 0.7.1; MPI MPICH 4.1.2 (mpi4py-mpich 3.1.5); MPI input walker count is per rank, while Q2b CLI requests global total walkers.
- Q2a outputs were not modified. Q2b raw estimator HDF5 files remain on the server and are ignored by Git.

## Reused trial quality

| K | Loaded determinants | Variational energy (Eh) | Variance (Eh²) | Participation ratio | Trial-file SHA256 | Support SHA256 | Coefficient SHA256 |
|---:|---:|---:|---:|---:|---|---|---|
| 100 | 100 | -116.327708973 | 0.065350 | 2.018 | `5e00a73ba1cc1a91c55f4dd58264ddc47cdee40380e490ded7359e572ccc6c43` | `5692a1c8ef7cb20302011a624cd126e84688975a69d81e781a8eeb9e38191136` | `c89112541208f5b3ba5d267530ec45b55775787f5beeaca573c848b022388a19` |
| 1000 | 1000 | -116.380274472 | 0.044717 | 2.686 | `9f137df516b4c6f95b28943857d65ee8fdbfbea1893a716065d0660bb6ffd68e` | `d9d473df7cfde5885b19550ac93ad44f5898ed067e432655ea2284039ad94186` | `6c8855b99be9bbf0843ae6a2af0f3fe7fdf6628fad3bc6ef561c584930b18ae5` |

## MPI scaling and memory

The scaling points used K=1000, seed 2711, dt=0.005, 1024 total walkers, 50 propagation steps (τ=0.25), five steps per block, and 10 blocks. Each rank used one thread and was bound to one distinct physical core. Hydra mapped ranks by NUMA node; memory was bound to the listed nodes.

| Ranks | Walkers/rank | Propagation s/τ | Setup-inclusive wall (s) | Speedup vs 1 rank | Sum rank-peak RSS (GiB) |
|---:|---:|---:|---:|---:|---:|
| 1 | 1024 | 912.08 | 239.2 | 1.00× | 23.69 |
| 2 | 512 | 475.35 | 130.3 | 1.92× | 24.05 |
| 4 | 256 | 259.81 | 77.8 | 3.51× | 24.75 |
| 8 | 128 | 156.13 | 50.5 | 5.84× | 26.13 |

Eight ranks gave the shortest propagation time: 5.84× faster than one rank and 1.66× faster than four ranks. The sum of per-rank peak RSS stayed between 23.7 and 26.1 GiB across the ladder, showing no large memory replication. Primary runs used eight ranks (two per NUMA node, 128 walkers/rank).

## MPI correctness preflight

The same K=100 trial, seed 2601, dt=0.005, 64 total walkers, two blocks × five steps/block (τ=0.05) ran with one and two ranks. Result: **PASS**. Actual loaded determinant count and requested global walker count matched; both energy/weight series were finite; population-control guards passed; rank CPU sets were distinct physical cores. The initial estimator differed by 1.42e-08 µEh, while subsequent stochastic estimates were allowed to diverge. Maximum global-weight deviation from target was 2.07%, below the 20% trigger.

## Primary τ=20 runs

The primary settings were dt=0.005, 1024 total walkers, eight ranks, five steps per estimator block, and 800 blocks = 4000 steps = τ=20. Frozen fresh seeds: 2801, 2802, 2803. ipie records an initial estimator at τ=0; analysis excludes it. Longer replacements, if used, start from initialization with the same seed and are never concatenated with shorter trajectories.

| K | Seed | Total τ | Accepted burn-in τ | Stationary | τ≥10 diagnostic mean (Eh) | Diagnostic autocorrelation SE (mEh) | τint (blocks) | ESS | Population gate |
|---:|---:|---:|---:|:---:|---:|---:|---:|---:|:---:|
| 100 | 2801 | 20.0 | not selected | no | τ≥10: -116.43412012 | 1.21 | 13.54 | 14.8 | stable |
| 100 | 2802 | 20.0 | not selected | no | τ≥10: -116.43365463 | 1.73 | 25.68 | 7.8 | stable |
| 100 | 2803 | 20.0 | not selected | no | τ≥10: -116.43474992 | 1.82 | 25.77 | 7.8 | stable |
| 1000 | 2801 | 20.0 | 10 | yes | τ≥10: -116.43726683 | 0.76 | 13.82 | 14.5 | stable |
| 1000 | 2802 | 20.0 | not selected | no | τ≥10: -116.43729286 | 1.53 | 37.21 | 5.4 | stable |
| 1000 | 2803 | 20.0 | not selected | no | τ≥10: -116.43689231 | 1.71 | 30.66 | 6.5 | stable |

### Group stationarity results

| K | All three seeds stationary and compatible | Common burn-in τ | Group mean (Eh) | Within-seed SE (mEh) | Between-seed SEM (mEh) | Reported SE (mEh) | Useful ≤1 mEh |
|---:|:---:|---:|---:|---:|---:|---:|:---:|
| 100 | no | None | — | — | — | — | no |
| 1000 | no | None | — | — | — | — | no |

## Decision and scientific interpretation

Decision: `Q2B_STANDARD_AFQMC_NO_GO`. Q2b compares only internal stationarity and uncertainty; it does not report an AFQMC bias against the hidden reference.

1. Did 1024 walkers change behavior relative to Q2a's W=64 longer scans? **No demonstrated stationarity improvement**; Q2a's W=64 τ≈10/20 scans failed their internal plateau checks.
2. Did K=1000 equilibrate? **No**.
3. Did K=100 equilibrate? **No**.
4. Was 2048 walkers needed? **No**. Escalation record: `{'100': {'action': 'STOP_NO_GO', 'trigger_2048': False}, '1000': {'action': 'STOP_NO_GO', 'trigger_2048': False}}`.
5. Did MPI improve time-to-solution? **Yes**; eight ranks gave 5.84× propagation speedup over one rank at fixed global walkers.
6. Required burn-in: no common accepted burn-in was established for K100 or K1000; one K1000 seed passed individually, but the three-seed group gate did not.
7. Longest imaginary time: τ=20.0.
8. Independent-seed consistency was established for neither group: without a common accepted stationary region, seed compatibility is **not established** (empty pair-test list), rather than a measured plateau-level disagreement.
9. A post-burn group SE is not reportable for either K because no common accepted burn-in/plateau was selected. τ≥10 per-seed diagnostic SEs are shown in the run table only and must not be interpreted as plateau errors.
10. Is conventional ph-AFQMC usable for compact-trial calibration? **No, not yet** under the stated stationarity/precision gate.
11. Stable K regime: `[]`.
12. Failure categories are separated below; no timestep ladder was repeated in Q2b, and Q2a's means across dt were internally consistent but not stationary.

- **Equilibration:** classified from late windows, autocorrelation-aware late-window slope, middle-to-final comparison, running mean, and common-burn seed consistency.
- **Adaptive extension:** the prewritten helper requires every seed in a K group to have a latest late-window slope below 1.0 mEh/τ in magnitude and |z|<4. K=100 slopes were −1.44, −0.98, and −0.48 mEh/τ; K=1000 slopes were −0.50, −0.95, and −1.07 mEh/τ. The all-seed condition therefore failed for both groups (the K=1000 third seed was just above the slope cutoff), so the helper returned `STOP_NO_GO`. Neither τ=30 nor τ=40 replacements were launched. The 2048-walker trigger was also false.
- **Population control:** each run records global weight and weight-factor series; over-20% deviations and nonfinite values are checked separately from energy drift.
- **Statistical precision:** stationarity requires a reported seed-aware SE ≤1.0 mEh for promotion; the later production target remains ≤0.5 mEh.
- **Timestep bias:** Q2b fixed dt=0.005 as predeclared. It does not independently bound time-step bias; Q2a's tested means agreed within its uncertainty rule.
- **Physical-core budget:** primary run total ≈20.46 physical-core-hours; rescue ceiling 100 physical-core-hours.
- **2048 escalation:** no run is launched automatically; the recorded gate requires observable population-control trouble, plausible finite-population seed divergence, or a clear short-run stability gain.

### Plots

- [Energy traces and running means](convergence/q2b_energy_and_running_mean.png)
- [Late windows, slope fits, and seed means](convergence/q2b_stationarity_and_seed_means.png)
- [MPI scaling and memory](convergence/q2b_mpi_scaling_memory.png)
- [Population-control diagnostics](convergence/q2b_population_control.png)
- [2048-walker escalation diagnostic](convergence/q2b_2048_diagnostic.png)

### Reproducibility and validation

- Protocol: `research/2fe2s/sqd_afqmc/Q2B_EQUILIBRATION_PROTOCOL.md`.
- Runner: `scripts/afqmc_q2b/run_q2b.py`; analysis: `scripts/afqmc_q2b/analyze_q2b_equilibration.py`.
- Tests: `results/afqmc_q2b_2fe2s/validation/focused_tests.json`.
- Resource records: `results/afqmc_q2b_2fe2s/resource_summary.json`.
- All runner records contain the exact command, thread environment, rank affinity, NUMA policy, hashes, per-rank peak RSS, sampled concurrent RSS, and estimator hash.

## Downstream recommendation

Do not use standard ph-AFQMC as the downstream evaluator for the proposed hybrid workflow under this protocol. The reference remains unopened. A literature/API-only Q2c design note is provided at research/2fe2s/sqd_afqmc/Q2C_DESIGN_NOTE.md; no Q2c implementation or run was started.
This is a classical calibration decision; it does not by itself determine whether a future quantum trial can help.
