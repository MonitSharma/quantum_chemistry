# [2Fe-2S] status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED`
- Numerical convergence: `OPEN_NONPRIORITY`
- Hamiltonian: `2fe_2s_30e_20o`
- Certified energy: `-116.60560899122787 Eh` (`PySCF direct_spin0` independent Rayleigh replay)
- Exploratory energy: `-116.60560902656542 Eh` (`PySCF direct FCI`, unconverged)
- Blocker: The max_space=16 warm-start did not lower the independently replayed residual below 9.52e-5; tighter finite-CAS convergence and a two-sided spectral enclosure remain open questions.
- Next experiment: Primary: Use the certified full-CAS vector as the ground-truth calibration reference for determinant-selection, compression, orbital-basis, ML-proposal, and residual-sampling studies. Deferred: If tighter numerical FCI convergence later becomes scientifically necessary, reopen as a distinct high-memory eigensolver study rather than continuing the max_space=16→18 ladder.
<!-- CANONICAL-STATUS:END -->

See `CANONICAL_STATUS.json` for provenance, resources, external references, and certification gates.
