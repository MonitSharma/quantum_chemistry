# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `d2h_no_curve_replayed_all_nine_below_hci`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96150511525835 Eh` (`DMRG M4000 at 3.00A, D2h natural orbitals; one-site polish; independent replay`, unconverged)
- Blocker: All nine geometries are 0.6-15.9 microHa below QAT HCI as replayed finite-M states, but energies still fell 5-21 microHa from M3000 to M4000, so no geometry is a converged limit.
- Next experiment: Decide a per-geometry convergence claim: extrapolate in discarded weight from the recorded M2000-M4000 ladders and, where the target needs it, add one larger-M or refined-orbital step. Submission to the tracker is a team decision.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
