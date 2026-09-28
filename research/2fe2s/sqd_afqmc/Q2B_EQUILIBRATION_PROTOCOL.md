# 2Fe–2S Q2b equilibration rescue protocol

**Status:** prospective protocol, frozen before the primary Q2b outcomes are inspected.

## Scope and immutable inputs

Q2b tests whether the existing conventional ph-AFQMC calculation reaches a repeatable stationary regime with stronger multideterminant guides and a materially larger global walker population. It reuses Q2a's CAS(30e,20o), (15α,15β) Hamiltonian, its validated 210-vector Cholesky artifact (SHA256 `3048c3b40ee7571a3c1d98b594a749cdf5bd041766ac10927106767ed8e5e3fb`), and the `reoptimized_topK` trials at K=100 and K=1000. The expected Hamiltonian SHA256 is `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`; the frozen trial JSON file hashes are recorded in `chemistry/afqmc_bridge/q2b_protocol.py` and checked at every run. ipie must load exactly K determinants.

No external reference energy is available to Q2b runner or stationarity analysis. Neither burn-in, timestep, walker, rank, extension, nor classification decisions may use reference-energy bias. Q2a artifacts are read-only inputs; all Q2b code and outputs live in new paths.

## MPI and global walker definition

The existing `.venv` uses bundled MPICH 4.1.2 through `mpi4py-mpich` 3.1.5. ipie 0.7.1 explicitly defines `num_walkers` as walkers **per MPI rank**, with total walkers equal to `num_walkers × ranks`. The Q2b CLI accepts `--total-walkers`, requires divisibility by rank count, and records both counts. Each rank uses one thread (`OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1`) and Hydra `-bind-to core -map-by numa`; `numactl` constrains CPU and memory nodes to the nodes assigned for that rank ladder point. Affinity and per-rank peak RSS are recorded.

The short K=1000 scaling trials use the same seed, dt=0.005, 1024 global walkers, 5 steps per estimator block, and 10 blocks (50 steps, τ=0.25). Rank counts are 1, 2, 4, and 8. The measured propagation seconds per τ, total setup-inclusive wall time, rank RSS, aggregate RSS, and rank affinity select the primary layout. These are throughput trials only and are not included in equilibration statistics. The measured result selects **8 ranks, two per NUMA node**, for primary runs.

## Primary equilibration runs

Three fresh seeds, frozen before observing primary runs: **2801, 2802, 2803**. Run K=100 and K=1000 independently at dt=0.005, 1024 **total** walkers, and the best safe MPI layout from the scaling gate. Each primary run has 5 propagation steps per estimator block and 800 blocks: 4000 steps and τ=20. ipie also writes an initial estimator at τ=0; analysis discards it. Imaginary time is `blocks × steps_per_block × dt`; it is not the estimator-row count multiplied by dt.

At τ=20, evaluate the frozen stationarity diagnostics below without reading a reference energy. If the traces look flattening but do not pass, allow a prospectively longer replacement run at τ=30 (1200 blocks), and at most one final replacement at τ=40 (1600 blocks). ipie 0.7.1's AFQMC driver has no walker checkpoint/restart in this route; longer replacements start from initialization with the same seed and preserve the shorter files separately. Never concatenate separate trajectories. Do not exceed τ=40. The prewritten adaptive helper operationalizes “flattening” as follows: every available seed in the K group must have a latest candidate late-window slope with |slope| < 1.0 mEh per unit τ and |z| < 4; only then is a failed group gate extended. The implementation also records an independent 2048-walker trigger from population instability or seed divergence.

The resource ceiling is 100 aggregate physical-core-hours for the rescue. Estimate projected cost from measured scaling before launching all six primary runs. Stop sooner if the projected experiment would exceed the cap or threaten node memory. Do not run 2048 walkers unless the prospective 1024-vs-2048 trigger in the report is met.

## Frozen stationarity diagnostics

Analysis uses only completed estimator files from Q2b. For each seed, after removing the initial τ=0 estimator, test candidate burn-ins `{2.5, 5, 7.5, 10, 12.5}`. Divide the remaining trace into 2.5-τ windows. For a burn-in to pass, at least four late windows must be available (three adjacent comparisons), and all of these must hold:

1. The final three adjacent window-mean pairs agree within `max(1.0 mEh, 2 combined window SE)`.
2. Weighted slope of the late half of window means has `|z| ≤ 2`.
3. The middle stationary candidate window and final window agree within the same criterion.
4. The change between successive late-quarter running means is no larger than `max(1.0 mEh, 2 iid SE)`.
5. The selected burn-in is the smallest candidate that passes for all three seeds at a common value.

Estimate integrated autocorrelation time by an initial-positive paired autocorrelation sequence, and report both within-seed autocorrelation-adjusted uncertainty and between-seed SEM. Seed pairs must agree within `max(1.0 mEh, 2 combined autocorrelation-adjusted SE)`. A K group passes stationarity only when all three seeds pass and seed means are compatible. It is scientifically useful only when the larger of pooled within-seed SE and between-seed SEM is ≤1.0 mEh. Distinguish a stationary but under-resolved result from failure to equilibrate.

Each estimator file records the global walker-weight and weight-factor series. Material population-control trouble is defined prospectively as more than 5% of recorded blocks deviating by over 20% from target global weight, or any nonfinite weights. The 2048-walker gate is triggered only by observed population-control trouble, plausible finite-population seed divergence, a material population-dependent mean shift, or a short matched diagnostic showing a clear stability gain. Otherwise 2048 is not run.

## Decision and calibration gate

- K=100 and K=1000 both stationary with useful precision: `Q2B_PLATEAU_GO`; freeze a production protocol, then resume the selected classical trial calibration.
- K=100 fails but K=1000 passes with useful precision: `Q2B_STRONG_TRIAL_GO`; freeze the strong-trial protocol and resume only the stronger-K subset.
- Stationarity passes but uncertainty exceeds 1.0 mEh: `Q2B_STABLE_BUT_UNDERRESOLVED`; estimate bounded cost to improve it, without reporting a bias curve.
- Strong K=1000 fails the plateau gate after allowed τ extensions and resources: `Q2B_STANDARD_AFQMC_NO_GO`; stop standard calibration and write a Q2c design note only.

No resumed trial-size calibration, Eref load, or bias calculation is allowed until the applicable GO protocol is frozen in a separate `Q2B_FROZEN_AFQMC_PROTOCOL.md`. Target calibration SE is ≤0.5 mEh; this is separate from the 1.0 mEh stationarity utility threshold.

## Reproduction

Run `scripts/afqmc_q2b/run_q2b.py` through the launch commands recorded in `results/afqmc_q2b_2fe2s/`. Use `nohup`, a PID file, a dedicated log, and completion JSON for every long primary/extension job. Run `scripts/afqmc_q2b/analyze_q2b_equilibration.py` only after primary outputs complete. Raw HDF5 files remain on the server and are Git-ignored; summarize their hashes, diagnostics, and resource measurements in versioned JSON and Markdown.
