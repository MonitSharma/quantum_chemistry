# 2Fe–2S Q2c: AFQMC walker/estimator mechanism audit

**Final classification: Q2C_A_WALKERS_NONSTATIONARY.** The Q2b energy drift is accompanied by continuing changes in independent walker-distribution diagnostics. Per the predeclared stop rule, no alternate measurement-bra estimator or RHF paired run was implemented. Standard ph-AFQMC should be removed as the downstream evaluator in the proposed hybrid workflow.

## Scope and preserved state

This reference-blind investigation reused the frozen CAS(30e,20o), (15α,15β) Hamiltonian, 210-vector Q2a Cholesky representation, and K=1000 reoptimized_topK guide. The guide has 1000 determinants, Evar −116.38027447171825 Eh, and variance 0.04471711673180995 Eh². Hamiltonian SHA256 is 60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba; guide file SHA256 is 9f137df516b4c6f95b28943857d65ee8fdbfbea1893a716065d0660bb6ffd68e.

Q1 Fulqrum validation remains PASS (the existing Q1 report records FULQRUM_STRONG_GO). Q2a remains AFQMC_CALIBRATION_NO_GO. Q2b remains Q2B_STANDARD_AFQMC_NO_GO. Neither Q2a nor Q2b files were edited. The external reference energy was not read. No hardware, emulator, circuit, VQE, SQD sample, or Phase-B/full-CAS amplitude was used.

## What the existing Q2b data did and did not contain

For each K=1000 primary seed (2801, 2802, 2803), the saved HDF5 contains 801 block rows with global Weight and WeightFactor, aggregate HybridEnergy, and guide mixed ENumer, EDenom, ETotal, E1Body, and E2Body. The completion JSON also records energy and population-control series. Q2b population control remained stable: no nonfinite values, no blocks beyond the 20% weight-deviation guard, and maximum relative global-weight deviation was about 2.25%.

The files do not contain individual walker weights (so historical walker ESS is unavailable), per-walker overlaps, force-bias norms, per-walker Green functions/orbital occupations, walker orbital matrices/norms, or rank-resolved distributions. The existing HDF5 output therefore could not answer whether the underlying population evolved; aggregate energy components and global weight were marked proxy-only in the audit.

The audit of every available Q2b non-energy series, including late-window slopes and autocorrelation summaries, is recorded in audit/q2b_diagnostics.csv and audit/q2b_walker_audit.json. All rows are labelled PROXY_ONLY where appropriate; no unavailable walker statistic is imputed.

## Bounded same-seed walker diagnostic

To resolve the data gap, one read-only diagnostic run was performed with the same numerical setup and seed as Q2b K=1000 seed 2801: dt=0.005, 1024 global walkers, eight MPI ranks / 128 walkers per rank, five steps per estimator block, 400 blocks / τ=10. It used the frozen guide, Hamiltonian, and Cholesky files. Seed reuse was deliberate: the new standard energy and global-weight traces match the stored Q2b run exactly through τ=10, so the added measurement can be checked without stochastic-path ambiguity.

The diagnostic custom estimator runs after ipie's standard guide energy estimator. It records additive MPI block summaries of global weight and squared weight, effective sample size, guide-overlap log mean/variance and near-zero count, and weighted alpha/beta diagonal guide-Green populations and their per-orbital second moments. It reads walker arrays and checks their hashes before/after every call. The check passed for all blocks. Same-seed maximum absolute difference from Q2b was exactly 0 for guide energy, global weight, and global weight-factor series.

The run used the existing .venv and ipie 0.7.1, with OMP_NUM_THREADS=1, MKL_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, NUMBA_NUM_THREADS=1, OMP_DYNAMIC=FALSE. It was detached with nohup. Eight MPI ranks were mapped across NUMA nodes 0–3, two ranks per node, and memory was bound to nodes 0–3. Each rank's affinity is the pair of SMT sibling logical CPUs belonging to one physical core; each pair belongs to a distinct physical core, so the eight ranks used eight physical cores without rank oversubscription. Per-rank CPU affinity and environment are saved in the completion record.

Actual wall time was 1047.84 s (17.46 min), propagation time 1035.71 s, or 2.329 physical-core-hours. Summed peak RSS was 26.13 GiB across ranks (about 3.27 GiB/rank). The run completed with finite estimates and no overlap below 1e-12.

## Walker-distribution evidence

The guide energy continues to fall over the diagnostic: its fitted late-window slope over τ=2.5–10 is −3.19 mEh/τ (descriptive three-window fit; z=−9.05 before any between-window dependence adjustment). This is consistent with the Q2b observation that candidate late-time energy slopes and plateaus failed across seeds.

The independent walker summaries also evolve:

| Diagnostic | τ=2.5–5 mean | τ=5–7.5 mean | τ=7.5–10 mean | Interpretation |
|---|---:|---:|---:|---|
| Walker ESS / 1024 | 0.9935 | 0.9799 | 0.9556 | Steady loss of effective population; trajectory minimum 0.9375 |
| Mean log guide-overlap magnitude | −2.125 | −2.954 | −3.649 | Overlap scale keeps shifting downward; slope −0.301 per τ |
| Variance of log guide-overlap magnitude | 0.391 | 0.706 | 1.075 | Overlap distribution continues broadening |
| Mean weighted orbital-occupation variance, alpha | 0.00119 | 0.00174 | 0.00249 | Walker one-body population spread more than doubles |
| Mean weighted orbital-occupation variance, beta | 0.00119 | 0.00174 | 0.00249 | Same trend, as expected for this spin-balanced setup |
| Near-zero guide-overlap fraction | 0 | 0 | 0 | No overlap collapse detected |

The RMS change in the weighted mean orbital-occupation vector from early to late samples was modest (about 0.013 per orbital), but this does not erase the independent changes in effective population, overlap scale/spread, and one-body population spread. This is evidence of unresolved walker-distribution evolution, not a claim that the population collapsed. The global population controller remained stable while the weighted walker ensemble continued to change.

The reference-blind diagnostic summary, all window estimates, raw HDF5 (ignored by Git), completion JSON, exact command, environment, and plot are in audit/. The plot is audit/q2c_a_walker_diagnostics.png.

## ipie 0.7.1 behavior inspected

The installed source was read directly. ipie/estimators/energy.py:114 calls the guide trial's calc_greens_function, evaluates local_energy, and forms weighted numerator/denominator and one-/two-body components. ipie/estimators/handler.py registers the standard energy estimator first and adds custom estimators by name; a duplicate key replaces, while a new key appends. Each estimator computes local rank data; print_block MPI-reduces additive buffers with SUM before post-reduction. ipie/qmc/afqmc.py passes additional_estimators through setup_estimators. The custom diagnostic used EstimatorBase and did not mutate walker state.

## Why Q2c-B was stopped

The frozen decision rule says to stop if several independent walker/distribution diagnostics show continuing late evolution. That rule was met by the evolving ESS ratio, overlap distribution, and orbital-population variance, while guide energy also remained nonstationary. A different measurement bra does not repair an evolving propagation population. Therefore:

- Q2c-A: Q2C_A_WALKERS_NONSTATIONARY.
- Alternate-trial energy estimator: not implemented; stopped at the Q2c-A gate.
- Identical-bra parity, paired mutation-safety comparison, RHF preflight, and three-seed Q2c-B panel: not run and not applicable.
- No external reference comparison was made.
- No K=2000/4000, new guide, or quantum calculation was started.
- New Q2c propagation used 2.329 physical-core-hours, well below the suggested 50 core-hour ceiling.

## Project recommendation

Remove standard ph-AFQMC from the primary downstream evaluator role for this hybrid project. This result is specific to the tested ph-AFQMC guide/setup and does not prove that every AFQMC formulation fails. It does show that the proposed downstream evaluator is not qualified within the tested bounded protocol.

Use direct variational Fulqrum energy as the primary metric in the next hybrid architecture:

Helios or simulated SQD/CSQD → joint 40-bit samples → recovery/filtering → Fulqrum projected variational solve

This path evaluates the recovered sampled subspace directly. It preserves joint alpha/beta bitstrings, is not restricted to the classical Stage 2b Arm-A candidate universe, and uses Fulqrum's exact projected variational solve. Matched classical sample generators remain necessary. This is a design recommendation only; Q3 is not started automatically.

## Validation

Focused Q1 Fulqrum, Q2, Q2b, and Q2c tests: 93 passed, 0 failed. Q2c test results are also stored in validation/focused_tests.json. Q1 numerical validation is unchanged and recorded in results/fulqrum_q1_2fe2s/validation.json.
