# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_provenance_audit_retained_mps_gate_complete_m500_tournament_complete`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`3.00A HPC DMRG, M=2000, fiedler`, unconverged)
- Blocker: Historical 5c80... and live ec6ce6... 3.00A FCIDUMP equivalence is not established because the historical bytes are unavailable. M=500 tournament records are partial finite-M bounds; M=1000 survivor continuation is pending.
- Next experiment: Warm-start the selected fiedler and gaopt survivors from M=250,500 to M=1000 at 1.10A, 2.00A, and 3.00A after verifying checkpoint compatibility and live HPC state.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
