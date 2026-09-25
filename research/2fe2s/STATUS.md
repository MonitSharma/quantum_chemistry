# [2Fe-2S] status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED`
- Numerical convergence: `OPEN_NONPRIORITY`
- Hamiltonian: `2fe_2s_30e_20o`
- Certified energy: `-116.60560899122787 Eh` (`PySCF direct_spin0 with independent Rayleigh replay`)
- Exploratory energy: `-116.60560902656542 Eh` (`PySCF direct FCI`, unconverged)
- Blocker: The max_space=16 warm-start did not lower the independently replayed residual below 9.52e-5; tighter finite-CAS convergence and a two-sided spectral enclosure remain open questions.
- Next experiment: Phase 2: Freeze N2 geometry-indexed provenance and begin retained-MPS/representation analysis. Keep 2Fe production work frozen and use its certified full-CAS vector as the ground-truth calibration system for determinant-selection, compression, orbital-basis, ML-proposal, and residual-sampling studies. Deferred: If tighter numerical FCI convergence later becomes scientifically necessary, reopen as a distinct high-memory eigensolver study.
<!-- CANONICAL-STATUS:END -->

## Phase 1 disposition

```yaml
PHASE_1: COMPLETE
variational_record: CERTIFIED
hamiltonian_provenance: PASS
wavefunction_preservation: PASS
independent_rayleigh_replay: PASS
particle_number_rdm_checks: PASS
spin_check: PASS
bounded_continuation: NO IMPROVEMENT
numerical_eigensolver_convergence: NOT ESTABLISHED
max_space_18_escalation: NOT JUSTIFIED UNDER THIS PROTOCOL
further_record_seeking: STOP
future_high_memory_fci_convergence_study: DEFERRED / OPTIONAL
primary_future_role: GROUND-TRUTH ALGORITHM CALIBRATION SYSTEM
```

2Fe-2S production work is frozen. The retained full-CAS vector is now a reference dataset for algorithm research; tighter FCI convergence is a separate optional study.

See `CANONICAL_STATUS.json` for provenance, resources, external references, and certification gates.

## Separate Block2 MPS reference work

The exploratory Block2 MPS ladder uses FCIDUMP LF hash
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` and the
Fiedler ordering recorded in the [ladder guide](classical/BLOCK2_DMRG_LADDER.md).
M=4000 finished 10 sweeps and met its two-cycle convergence criterion. Its best
direct persisted-MPS energy is `−116.60560651330825 Eh`; an independent fresh-
process replay of the final M=4000 checkpoint is not recorded. This later,
separate MPS study does not change the frozen Phase 1 FCI disposition.

The older FCI certificate's `e95634…` hash is reproduced by converting the
`bd6ef…` FCIDUMP from LF to CRLF; the exact integral comparison is recorded in
the [Hamiltonian reconciliation](../../results/2fe2s_hamiltonian_reconciliation/README.md).


## Later full-space Davidson follow-up

The canonical Phase-1 `direct_spin0` disposition above remains preserved. A later, separate Phase-A run exactly reproduced QAT issue #239 from the canonical FCIDUMP; controlled Phase B then continued that explicit `direct_spin1` vector. The best fresh-verified Phase-B Rayleigh value is `−116.60560912042881 Eh` with residual `9.8649e−8 Ha`, norm² `0.9999999999999993`, RDM/direct difference `3.98e−13 Ha`, and ⟨S²⟩ `5.96e−11`. The energy shift from Phase A is only `−2.50e−12 Ha`; the material gain is the roughly sevenfold residual reduction.

Phase B completed two 32-update max-space-64 blocks and eight updates of block 3 before PySCF reported a linearly dependent trial subspace. A fresh restart returned zero updates, so the workflow stopped safely. The `1e−8 Ha` residual target was not met. Max-space-96 was not launched because the specified B64 stall/cap condition was not satisfied. Phase A and the Hamiltonian remain unchanged. Full compact record: [Phase B report](../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md).


## Zero-HQC core-oracle gate (interim)

A separate zero-HQC study is evaluating frozen core10/core12 embeddings with selected environment excitations. At the 2026-09-25 snapshot, 54/70 planned points were complete (27 per core); the largest n=500 and n=1,000 CT2 spaces remained. The best completed point for either core was still well above the HI-VQE comparison threshold, so there is no GO/NO-GO conclusion yet. The two CPU jobs are detached with `nohup`; no provider or hardware work has started.

See the [dated report, CSV, JSON, and plots](CORE_ORACLE_PROGRESS.md). This interim experiment does not revise the frozen Phase-1 or Phase-B records above.
