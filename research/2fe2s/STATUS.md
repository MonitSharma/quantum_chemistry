# [2Fe-2S] status

## BS-SQD comparator and extrapolation check — 2026-11-24

IBM + RIKEN BS-SQD ([arXiv:2611.04496](https://arxiv.org/abs/2611.04496)) reaches −116.603964 Eh
(+1.65 mEh vs our full-space vector) at 87 % of the space; HI-VQE (+0.83) and our Arm A singlet (+0.24)
remain ahead. An explicit orbital rotation reproduces the deposit integrals to within 1e-13 Eh. Using
our exact answer, their subspace extrapolation lands 0.69 mEh below FCI. The same ansatz applied to the
five largest Arm A checkpoints through 2.27 M determinants lands 0.87 mEh below FCI, with a bootstrap
σ of 0.08 mEh. See the
[comment](../4fe4s/hybrid/EXTRAPOLATION_COMMENT.md). On their ibm_fez 500k pool at d = 65,536, sampled
strings give +74.3 mEh, random +92.7, Hamiltonian-driven selection without samples +12.2
([results](../4fe4s/hybrid/bs_sqd_zenodo/README.md)). 0 HQC spent.

## Classical closeout — 2026-11-04

Classical work is closed ([checkpoint](../CHECKPOINT_20261104.md)); 2Fe-2S is the calibration
system for quantum samplers. The Stage A product-space vectors are now retained and replayed
(fresh process and PySCF full space, 3e-12 Eh). Penalized vectors have physical projected
residuals of 1.3–3.7e-3 Eh; unpenalized ones converge to 9e-9 Eh but have ⟨S²⟩ 0.030 (7,000
strings) and 7.8e-4 (10,000). None passes the singlet gate. The ideal-sampling coverage model now
uses the joint α/β shot distribution. [Records](../../results/server_campaigns_20261104/README.md).

## Helios zero-HQC preparation — 2026-10-02

The Phase A / QAT plot annotation is fixed. The independent physical-H/S² audit
passed and confirmed the previous recovery vector's rejection. Published SQD
integrals match our canonical Hamiltonian byte-for-byte; a bounded public-sample
projection replay passed, with raw decoder certification still open.

Three unfitted joint 40-qubit circuits compile and have free Helios-1SC quotes
(100 shots: A 71, B 104, C 86 predicted HQC at 95% confidence). All ideal smoke
and 27-point initialization-scan jobs completed under nohup. A small selected-space
singlet repeated across three seeds at −116.22176028197556 Eh, still 382.922 mEh
above the provisional HI-VQE comparison. This is not trained-circuit promotion;
paid execution remains on hold and 0 HQCs were spent. See the
[preparation evidence](../../results/2fe2s_helios_preparation_20261002/README.md).

## Zero-HQC sampling follow-up — 2026-10-02

The 1 October MPS-sampling feasibility run is **INCONCLUSIVE / VALIDATION
FAILED**, not a validated negative result. Fifteen points returned raw energies;
three larger points hit the resource cap. Sampled occupations failed the MPS
1-RDM check, none of the returned points passed the numerical/singlet gates,
and recovery stopped before running. No paid HQC was spent.

The corrected workflow **completed** all 10 cases / 30 stages in 5.973 hours.
Conversion parity and 24,576-draw occupation validation passed. No sampled
case passed the combined acceptance gates; the only solver-converged stage
was one-determinant HF. Best raw energy −116.42539164869234 Eh is 179.290 mEh
above the recorded HI-VQE comparison and fails physical-residual and singlet
checks. This closes the tested workflow without a hardware promotion; it is
not an algorithm-wide limit. See the [closeout](../../results/2fe2s_zero_hqc_gate_20261002/README.md)
and [overnight review](../../results/2fe2s_zero_hqc_gate_20261001/REVIEW_20261002.md).
The certified classical record below is unchanged. Paid execution remains on hold.

<!-- CANONICAL-STATUS:BEGIN -->
- State: `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED`
- Numerical convergence: `OPEN_NONPRIORITY`
- Hamiltonian: `2fe_2s_30e_20o`
- Certified energy: `-116.60560912042881 Eh` (`PySCF direct_spin1 Davidson Phase B with independent Rayleigh verification`)
- Exploratory energy: `-116.60560902656542 Eh` (`PySCF direct FCI`, unconverged)
- Blocker: The Phase-B explicit vector has residual 9.8649e-8 Eh after a sevenfold reduction, but the 1e-8 Eh target and a two-sided spectral enclosure remain open.
- Next experiment: Classical work closed on 4 Nov 2026 (research/CHECKPOINT_20261104.md). Keep 2Fe-2S as the calibration benchmark: develop samplers against the full-space vector and the retained product-space controls (results/server_campaigns_20261104), with physical projected residual and S2 reported for every selected-space energy; promote hardware work only after it beats matched classical proposals under a declared resource budget.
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


## Zero-HQC core-oracle gate (final)

A separate zero-HQC study evaluated frozen core10/core12 embeddings with selected environment excitations. Both grids completed (70/70 points total) and the final decision is **`NO_GO_CORE_SPLIT`**. The best core10/core12 points are −116.4440460318/−116.4456704210 Eh, both far above the HI-VQE threshold. No provider or hardware work was started.

See the [final report, CSV, JSON, and plots](CORE_ORACLE_PROGRESS.md). This separate experiment does not revise the frozen Phase-1 or Phase-B records above.

## Q2 classical ph-AFQMC calibration

The CPU-only Q2 bridge passed Hamiltonian reconstruction and Fulqrum/ipie trial-energy parity. Q2a's bounded timestep and 64-walker equilibration scans did not reach the predeclared plateau criteria, so no production AFQMC bias curve was run. Q2b then reused the same Hamiltonian, Cholesky vectors, and K=100/K=1000 trials with 1,024 total walkers, eight NUMA-mapped MPI ranks, and three fresh seeds per K through τ=20. The reference-blind group stationarity gate still failed for both K values; no 2048-walker trigger or frozen production protocol resulted. Q2b is classified **Q2B_STANDARD_AFQMC_NO_GO** for this setup. The external reference remains unopened and no AFQMC bias curve was run. This does not revise the classical Phase-B certificate above.

See the [Q2a report](../../results/afqmc_q2_2fe2s/REPORT.md), [Q2a protocol](sqd_afqmc/Q2_AFQMC_PROTOCOL.md), [Q2b report and plots](../../results/afqmc_q2b_2fe2s/REPORT.md), [Q2b equilibration protocol](sqd_afqmc/Q2B_EQUILIBRATION_PROTOCOL.md), and [Q2c design-only proposal](sqd_afqmc/Q2C_DESIGN_NOTE.md).

Q2c later classified the walkers as nonstationary, and standard ph-AFQMC left the primary evaluator role ([Q2c decision](sqd_afqmc/Q2C_NO_GO_DESIGN.md)). The 9 November review of [arXiv:2611.08151](https://arxiv.org/abs/2611.08151) identified a chemically accurate CAS(30e,20o) QC-QMC result using NOCI surrogates trained on hardware overlap data from FCI-taught circuits. Hamiltonian equivalence is open. The [Q2d literature note](sqd_afqmc/Q2D_LITERATURE_NOTE.md) proposes a classical trial test using the certified full-space vector.
