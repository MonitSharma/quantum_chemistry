# Q2 AFQMC protocol status: NOT FROZEN

**Status: Q2-C failed; no production protocol was frozen.**

This records the internal gates and exploratory settings actually tested. It is deliberately not a production protocol. No full trial-size AFQMC curve was run.

## Frozen physical problem

- Hamiltonian SHA256: 60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba.
- CAS(30e,20o), 20 spatial / 40 spin orbitals, (15,15), original RHF spatial ordering, ecore=0.
- Classical parent: deterministic Q1 K=10,000 selected-CI state; compact ranking fixed from parent determinant weights.
- ipie 0.7.1, source-tree SHA256 d424cfff016a83fd3dfe8ad8b516b9bc307a681ca8f27155686f6e8c8ad2a877.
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

Bounded exploratory work used 4.72 aggregate single-process core-hours; peak RSS 6.17 GiB. Further propagation is not part of this Q2 pass without a new resource cap and concrete equilibration strategy.
