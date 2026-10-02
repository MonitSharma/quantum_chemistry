# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `M2500_anchors_replayed_3p00_stage_interrupted`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96148284582338 Eh` (`DMRG M2500 at 3.00A; audited interrupted retained state`, unconverged)
- Blocker: Both anchor states are independently evaluated. 0.90A passes its fixed-M solver gate but lacks bond-dimension convergence. 3.00A stopped after 21/24 sweeps at the 18-hour guard; its saved BEST state is validated, but the M2500 stage is incomplete. Neither state is an exact-ground-state certificate; seven other geometries retain historical replay mismatches.
- Next experiment: Continue a byte-verified copy of the audited 3.00A BEST state with a small bounded zero-noise M2500 run, saving per-sweep retained energies and an independent final replay. Measure actual sweep scaling before larger M; test bond-dimension convergence and repair remaining geometry replay mismatches before curve-wide claims.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
