# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_bounded_fiedler_production_running`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`HPC DMRG hpc_forward at 3.00A, M=2000, fiedler`, unconverged)
- Blocker: Historical 5c80... and live ec6ce6... 3.00A FCIDUMP equivalence is not established because the historical bytes are unavailable. N2 finite-M results remain exploratory until independent replay and geometry-specific certification are complete.
- Next experiment: Allow the live nine-geometry Fiedler campaign to finish, then independently replay every retained checkpoint before ranking or promoting any energy.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
