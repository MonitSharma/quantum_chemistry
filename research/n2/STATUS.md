# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `followup_running_M2500_continuation_M3000_gated`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96148284582338 Eh` (`DMRG M2500 at 3.00A; audited interrupted retained state`, unconverged)
- Blocker: Anchor checkpoints are verified; fixed-M and bond-dimension convergence remain incomplete. Seven historical geometry checkpoint tensor sets and historical FCIDUMP bytes were not found on the current server. Those audits remain blocked by missing source evidence.
- Next experiment: Inspect the detached follow-up campaign launched 2026-10-02: 0.90A M3000; 3.00A actual-sweep thread benchmark, eight zero-noise M2500 sweeps, then M3000 only after replay and retained-stability gates. Review final state evaluations and bounded resource outcomes; recover missing historical bytes before repairing the older curve records.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.
