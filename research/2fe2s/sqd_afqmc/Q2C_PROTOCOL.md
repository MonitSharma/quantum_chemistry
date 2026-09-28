# Q2c AFQMC guide/measurement-state mechanism test

Status: complete; final classification Q2C_A_WALKERS_NONSTATIONARY. Reference-blind. Q2a and Q2b are frozen and untouched. No external reference was loaded. No quantum service, emulator, circuit, VQE, SQD sample, or full-CAS/Phase-B amplitude was used.

## Frozen model and guide

- CAS(30e,20o), (15α,15β), original orbital ordering.
- Hamiltonian SHA256: 60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba.
- Existing Q2a Cholesky artifact, 210 vectors, SHA256: 3048c3b40ee7571a3c1d98b594a749cdf5bd041766ac10927106767ed8e5e3fb.
- Guide is unchanged reoptimized_topK K=1000; Q2a file SHA256: 9f137df516b4c6f95b28943857d65ee8fdbfbea1893a716065d0660bb6ffd68e; 1000 determinants, Evar −116.38027447171825 Eh, variance 0.04471711673180995 Eh².
- ipie 0.7.1 from the existing .venv; do not recreate the environment.

## Q2b saved data audit

Each primary seed saved 801 estimator rows in ignored estimators.h5. The block walker properties are Weight, WeightFactor, and HybridEnergy. The standard energy estimator stores ENumer, EDenom, ETotal, E1Body, and E2Body. Completion JSON also contains global weight/factor series, population summaries, energies, and resource metadata.

These outputs do not preserve individual walker weights (so walker ESS cannot be reconstructed), per-walker overlaps/log-overlaps, force-bias norms, per-walker Green functions/orbital occupations, orbital matrices/norms, or rank-resolved walker distributions. Aggregate energy components and population summaries are proxies only. Accordingly, the existing-output result is Q2C_A_INCONCLUSIVE; see results/afqmc_q2c_2fe2s/audit/q2b_walker_audit.json and .csv.

## Exact ipie 0.7.1 source inspection

- ipie/estimators/energy.py:114: EnergyEstimator.compute_estimator calls trial.calc_greens_function(walkers), then local_energy(...); it accumulates weighted energy numerator, denominator, and one-/two-body contributions. post_reduce_hook divides energy components by the global denominator.
- ipie/estimators/handler.py: EstimatorHandler registers predefined energy first. AFQMC.setup_estimators inserts additional_estimators by dictionary assignment; a duplicate name replaces an estimator, while a new key appends. compute_estimators calls each estimator on local walkers. print_block performs MPI Reduce with SUM over additive buffers before post_reduce_hook; the next energy shift is selected from HybridEnergy.
- ipie/qmc/afqmc.py: AFQMC.run(..., additional_estimators=...) passes the dictionary into setup_estimators; custom estimators are evaluated for initial estimation and each block.
- ipie/estimators/estimator_base.py: custom estimators expose _data, _shape, scalar_estimator, and compute_estimator; the handler sums their returned arrays across ranks.
- Guide Green-function implementations are in ipie/estimators/greens_function_multi_det.py and ipie/trial_wavefunction/particle_hole.py; local-energy dispatch is in ipie/estimators/local_energy.py and energy.py.
- The diagnostic estimator runs after the standard guide estimator. It reads walkers.ovlp, Ga/Gb, weights, and orbital matrices and checks state hashes before/after each call. It does not recalculate a Green function, alter a trial, or write walker state.

## Bounded Q2c-A diagnostic

Existing data cannot resolve the mechanism. One same-seed reproduction is launched as a bounded read-only diagnostic: seed 2801, K=1000, dt=0.005, 1024 total walkers, eight MPI ranks (128/rank), steps/block=5, tau=10 (400 blocks), pinned to NUMA nodes 0–3 with one thread/rank. It collects additive summaries of global weight and weight-square sums, log-overlap moments and near-zero overlap counts, plus weighted alpha/beta diagonal guide-Green populations and their second moments. Per-call hashes detect mutation of propagation state. The seed matches Q2b seed 2801 so the standard energy/population trajectory can be compared to its saved record.

Command, environment, nohup PID, log, HDF5, and completion record are in results/afqmc_q2c_2fe2s/audit/tau10_seed2801_readonly/k1000_w1024_seed2801_r8/. Actual wall time was 1047.84 s, propagation time 1035.71 s, summed peak RSS 26.13 GiB, and cost 2.329 physical-core-hours; see results/afqmc_q2c_2fe2s/resource_summary.json.

First compare overlap, ESS, and one-body populations over 2.5-tau windows with the guide energy trace. Multiple independently evolving distribution diagnostics mean Q2C_A_WALKERS_NONSTATIONARY and stop. If they look materially more stable than energy, classify Q2C_A_ESTIMATOR_HYPOTHESIS_PLAUSIBLE and continue to parity/mutation gates. If the short trace still cannot discriminate, classify Q2C_A_INCONCLUSIVE and stop.

## Q2c-B gates if A passes

No paired estimator or RHF measurement run is authorized by this protocol until Q2c-A is decided. If it passes, keep guide, Hamiltonian, CI coefficients, timestep, population, and phaseless propagation unchanged. The primary measurement bra is the existing canonical RHF determinant, validated as Q2a K=1. A new estimator must preserve guide state and MPI-sum its weighted numerator/denominator. Before RHF, identical-bra parity is required with per-block energy error ≤1e-9 Eh, numerator/denominator agreement, and single-rank and eight-rank checks. Same-seed ordinary versus additional-estimator runs must show unchanged stochastic histories.

Only after those gates may one RHF preflight and the frozen three-seed panel (new seeds 2901, 2902, 2903; K=1000; dt=.005; 1024 walkers; eight ranks; tau=20) run. A prospective estimate must keep all new Q2c propagation under 50 physical-core-hours. No reference energy is accessible during estimator choice, run selection, stationarity analysis, or classification.

Analyze guide energy, measurement energy, and their paired difference separately using Q2b-style candidate burns, 2.5-tau windows, autocorrelation/ESS, late slopes, running means, and seed compatibility. Require a reference-blind stable region in at least three seeds and compatible seed means before any GO classification. A stable different-bra mixed estimator is not variational and is not proof of accurate energy.

## Reference isolation and stopping

Q2c analysis code must not read STATUS or a reference-energy file. Post-hoc reference comparison is allowed only after stable estimator classification is frozen as Q2C_MEASUREMENT_EFFECT_DETECTED or Q2C_STANDARD_RECOVERY in a separate script. Do not adjust threshold, seed, burn-in, or estimator afterward.

If Q2c stops at an A no-go/inconclusive result, recommend removing AFQMC as the downstream evaluator and retain direct variational Fulqrum energy in this architecture:

Helios or simulated SQD/CSQD → joint 40-bit samples → recovery/filtering → Fulqrum projected variational solve

This differs from Stage 2b classical determinant proposal: it consumes joint alpha/beta samples from a many-body state, has no Arm-A candidate-universe restriction, and evaluates the recovered subspace with Fulqrum. Matched classical sample generators remain necessary. Do not start Q3 automatically.

## Final Q2c-A classification

The diagnostic completed without nonfinite estimates, near-zero guide overlaps, or mutation-guard failures. Its guide energy, global weight, and weight-factor sequences were bitwise identical numerically to the corresponding first 401 Q2b seed-2801 rows (maximum absolute difference 0). The output therefore confirms the added measurement did not alter the stochastic path.

The three 2.5-tau diagnostic windows from τ=2.5 to 10 show ESS/N decreasing 0.9935 → 0.9799 → 0.9556, mean log-overlap decreasing −2.125 → −2.954 → −3.649, log-overlap variance increasing 0.391 → 0.706 → 1.075, and mean orbital-population variance increasing 0.00119 → 0.00174 → 0.00249. No overlap became near-zero. These are multiple changing walker-distribution summaries, not only an energy statistic. Combined with Q2b's continuing guide-energy drift, the prospective rule gives Q2C_A_WALKERS_NONSTATIONARY. The population controller itself was stable; the diagnosis is ongoing weighted-ensemble evolution rather than population collapse.

Stop at Q2c-A. Do not implement the paired alternate-bra estimator, run the RHF preflight, or launch the three-seed panel. The final interpretation and downstream design are recorded in results/afqmc_q2c_2fe2s/REPORT.md and research/2fe2s/sqd_afqmc/Q2C_NO_GO_DESIGN.md.
