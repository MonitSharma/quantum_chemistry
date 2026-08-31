# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `phase2_provenance_audit_retained_mps_gate_complete_m1000_survivors_complete_memory_gate_passed_bounded_production_pending`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96145686763388 Eh` (`HPC DMRG hpc_forward at 3.00A, M=2000, fiedler`, unconverged)
- Blocker: Historical 5c80... and live ec6ce6... 3.00A FCIDUMP equivalence is not established because the historical bytes are unavailable. N2 finite-M results remain exploratory until independent replay and geometry-specific certification are complete.
- Next experiment: Launch n2_production_v1 only after a fresh HPC availability check, using per-stage RSS safety gates and the measured M=1500/M=2000 ceiling; preserve each geometry independently.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
