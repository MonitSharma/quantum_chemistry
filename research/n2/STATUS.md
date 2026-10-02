# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `M2500_0p90_replay_verified_3p00_running`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.9614475043703 Eh` (`DMRG M2000 at 3.00A with fresh retained-state replay`, unconverged)
- Blocker: 0.90A M2500 retained energy replays and lies 6.276 microhartree below recorded HCI; bond-dimension convergence is not established. 3.00A remains in its capped M2500 run without a final replayed energy; the 18-hour guard expires 2026-10-02 at 12:42 Singapore time.
- Next experiment: Archive the verified 0.90A M2500 state. After the bounded 3.00A run ends, preserve and independently replay its best available checkpoint, explicitly labelling any incomplete stage, before considering a small zero-noise continuation. Benchmark actual sweep scaling before larger-M or full-curve expansion.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
