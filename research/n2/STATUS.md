# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `followup_complete_3p00_directional_gate_failed`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96148285727604 Eh` (`DMRG M2500 at 3.00A; independently replayed continuation; retained stability gate failed`, unconverged)
- Blocker: 3.00A retained tail spread 0.310300 microHa exceeds the unchanged 0.100 microHa gate despite stable Ritz energies. At 0.90A the M2500-to-M3000 gain is 3.500726 microHa, so representation convergence is unestablished. Seven historical geometry tensor sets and historical FCIDUMP bytes remain unavailable.
- Next experiment: Copied-checkpoint equivalent-canonical-form audit at 3.00A, four one-site zero-noise M2500 sweeps and independent replay. A distinct evidence gate may permit at most twelve M3000 sweeps; preserve the original failure. Defer larger-M 0.90A until a resource budget and accuracy target justify it.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
