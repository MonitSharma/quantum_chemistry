# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_provenance_audit_complete_retained_mps_gate_pending`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`3.00A HPC DMRG, M=2000, fiedler`, unconverged)
- Blocker: Historical 5c80... and live ec6ce6... 3.00A FCIDUMP equivalence is not established because the historical bytes are unavailable; retained-MPS replay is pending.
- Next experiment: Audit the retained 3.00A MPS read-only and replay its energy, then run the 1.10A/2.00A/3.00A M=500 representation panel.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
