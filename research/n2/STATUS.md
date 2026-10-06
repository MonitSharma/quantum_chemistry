# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_baseline_curve_complete_replay_energy_match_failed`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`HPC DMRG hpc_forward at 3.00A, M=2000, fiedler`, unconverged)
- Blocker: The nine live Fiedler checkpoints replay successfully for Hamiltonian, sector, ordering, and expectation evaluation, but every source/checkpoint energy comparison fails the 1e-8 Ha match gate. Results remain exploratory and no HCI crossing is claim-ready.
- Next experiment: Repair best-checkpoint persistence so the promoted source energy corresponds to the retained state, then rerun the targeted near-HCI campaign beginning with 0.90A and 3.00A.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
