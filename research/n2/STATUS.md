# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_provenance_audit_retained_mps_gate_complete_m1000_survivors_complete_stage_resources_measured`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`HPC DMRG hpc_forward at 3.00A, M=2000, fiedler`, unconverged)
- Blocker: Historical 5c80... and live ec6ce6... 3.00A FCIDUMP equivalence is not established because the historical bytes are unavailable. M=1000 survivor results are finite-M exploratory bounds; a safe M=1500/M=2000 extension still requires an explicit margin.
- Next experiment: Use the measured 3.00A GAOPT stage RSS and scratch data to decide whether bounded M=1500/M=2000 production is safe, then extend only within the measured resource margin.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
