# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `two_fresh_anchors_replay_verified_refinement_prepared`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.9614475043703 Eh` (`DMRG M2000 at 3.00A with fresh retained-state replay`, unconverged)
- Blocker: Fresh 0.90A and 3.00A checkpoints replay with zero energy difference. 0.90A optimization converged; 3.00A remains unconverged. Neither beats its recorded HCI reference or establishes bond-dimension convergence. Historical nine-point tensors are absent.
- Next experiment: Prepare isolated M2000-to-M2500 anchor restarts with measured thread calibration, two-NUMA-node memory allocations, 180 GiB per-job RSS guards, bounded sweeps, and independent replay. Launch only after the prepared plan is reviewed.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
