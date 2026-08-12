# BUDGET-SQD [2Fe-2S] Worklog

- [x] Initial repository/history/data inspection and baseline test capture (2026-08-03).
- [x] Created dedicated branch `codex/budget-sqd-2fe2s-completion`.
- [x] Created final-validation branch `codex/budget-sqd-2fe2s-final-validation`; completion status records the immutable pilot commit `08f136ca5a38e0a07897fbffcd6cd8270dcd64c0`.
- [x] Added portable determinant validation and Windows/WSL resource accounting.
- [x] Added eight-candidate circuit-pool manifest generator and non-submitting Helios preflight.
- [x] Added exact-joint augmentation helper with frozen duplicate policy.
- [x] Complete WSL/CUDA-backed numerical validation and classical E(K) campaign (20 seeds; CUDA device recorded, CPU exact-joint solver used).
- [x] Complete protocol/system manifests and plots.
- [x] Complete optional-backend status, CI tests, documentation, and final report.
- [x] Strengthen PySCF oracle to full projected-matrix comparison and add randomized closed/open-shell tests.
- [x] Add executable paired-spin circuit construction, local fixed-sector sampler, sample schema, S-CORE ablation, and K=100 augmentation results.
- [x] Add WSL CUDA smoke evidence and explicit dry-run hardware safety gate.
- [x] Configure default pytest to exclude legacy optional/expensive tests while preserving explicit integration commands.
- [x] Re-audit the pasted acceptance specification against the current result package.
- [x] Add common proposal determinant hashes/software versions and distinguish solver convergence from fixed-iteration ASCI diagnostics.
- [x] Make the Helios documentation explicitly non-submitting and approval-gated.
- [x] Refresh the 20-seed classical E(K) campaign with proposal provenance fields.
- [x] Run the explicit canonical [2Fe-2S] generator integration suite in WSL.
- [x] Verify CUDA-Q 0.15 on the NVIDIA target and run 80 local GPU shots across the frozen eight-circuit pool.
- [x] Add full classical distribution/status statistics, marginal-gain and confidence-interval plots, and regenerated joint-support overlap matrices.
- [x] Tighten the large-K sparse eigensolver and refresh the full 20-seed campaign: 322/322 exact-joint rows now pass residual certification with requested/effective tolerances recorded.
- [x] Add a reproducible WSL GPU add-on lock for CUDA-Q/CUDA 12/CuPy and record package provenance in the CUDA-Q smoke artifact.
- [x] Run the canonical CCSD proposal diagnostic at K=2000; preserve its unconverged status and exclude it from certified curves.
- [x] Commit logical stages; do not push and do not submit jobs.
- [x] Re-run WSL default/integration suites, correct executable reproduction commands, and freeze full scientific/CUDA package provenance in the system manifest.
- [x] Align the pinned Qiskit version with the verified WSL package tuple (`qiskit==2.5.1`).
- [x] Bound remaining historical README/status/hardware claims so they are not confused with current BUDGET-SQD evidence.
- [x] Correct the Helios dry-run costing boundary to distinguish maximum per-job HQC from cumulative campaign HQC.
- [x] Add and pass the machine-readable result-package validator (322 curve rows, 8 circuits, CUDA evidence, and zero submissions).
- [x] Record read-only Nexus Helios device discovery and preserve the compile-endpoint-unavailable boundary without submitting jobs.
- [x] Remove the conflicting optional qiskit-aer-gpu/cuQuantum stack from `.venv-qtm`; `pip check`, CuPy, CUDA-Q, and the default WSL suite are clean afterward.
- [x] Make circuit connectivity explicit as a connected spatial-orbital projection while retaining separate alpha/beta number conservation.
- [x] Add bounded DMRG CLI controls and run bounded 12- and 24-sweep M=16/32 attempts; preserve the improved but still `partial` strict status.
- [x] Disable new Helios-1E/emulator execution paths; preserve historical job artifacts while enforcing the submission-free task boundary.
- [x] Strengthen determinant convention validation for duplicate/negative occupations, active-space bounds, and particle-conserving excitation ranks; full suite now reports 28 passing tests.
- [x] Harden hardware safety checks for SHA-256 identities, finite HQC inputs, and explicit campaign caps; no submission path was enabled.
- [x] Complete common sample analysis metrics: spin-sector validity, excitation ranks, support growth, baseline overlap, and optional exact-joint energy/resource-normalized gains.
- [x] Add explicit frozen BUDGET-SQD S-CORE policy and ablation wrapper; regenerate `score_ablation.json` with primary/ablation separation and selection guard.
- [x] Tighten exact-joint solver tolerance certification to the declared residual tolerance and record nonzero-count/Python allocation metadata; all 322 existing rows satisfy the tightened criterion.
- [x] Standardize proposal-set access to ordered determinants/scores and make SHCI/DMRG optional-backend outcomes explicitly structured (`backend_unavailable`, `adapter_unavailable`, or `diagnostic_partial`).
- [x] Correct current documentation boundaries for historical hardware/emulator evidence, legacy budget figures, and the submission-disabled BUDGET-SQD task.
- [x] Add propagation and refresh tooling for exact-joint resource metadata; the bounded refresh uses an explicitly labelled Slater–Condon structural connectivity count and never fabricates numerical matrix nnz or Python-allocation values.
- [x] Synchronize completion audit/status artifacts with the frozen S-CORE wrapper and structural curve metadata evidence.
- [x] Add sampled peak-RSS provenance to the exact-joint solver and future E(K) rows; current validation remains green.
- [x] Bound large-K regeneration by aligning the sparse Krylov tolerance with the declared acceptance tolerance after the stricter hidden tolerance proved computationally excessive; interrupted regeneration attempts produced no replacement curve artifact.
- [x] Added an executable Qiskit regression covering all eight frozen candidates: 40-qubit sizing, 30-electron Hartree–Fock preparation, candidate-specific number-preserving gate counts, and the local conservation invariant; full tests and package validation pass.

- [x] Added exact optional-backend recovery commands and upstream references for Dice/SHCI installation, structured SHCI status inspection, and the bounded block2 DMRG smoke; unavailable/partial results remain explicitly non-certified.
- [x] Expanded result-package validation to enforce the eight certified baseline methods, requested K coverage, 20 stochastic seeds, all circuit hash/rationale metadata, and the frozen S-CORE primary/ablation policy.
- [x] Added truthfulness gates for required FINAL_REPORT limitations and the explicit partial/source-limited completion-audit statuses.
- [x] Clarified in FINAL_REPORT that the original external FCIDUMP was absent and the packaged FCIDUMP was deterministically generated from the frozen NPZ; CCSD remains diagnostic because its site-basis Fock approximation is not a certified determinant-basis mapping.
- [x] Disabled finalist-validation and replication `--execute` paths and added fail-closed regression tests; historical Helios records remain readable while no new paid job can be created.
- [x] Removed unreachable provider-execution code from the finalist and replication helpers; both are now provider-free cost/status reporters, leaving no `start_execute_job` call in the BUDGET-SQD validation helpers.
- [x] Added a static result-validator guard that rejects any future `start_execute_job` reintroduction into the three BUDGET-SQD Helios validation helpers.
- [x] Extended validation to prove the recorded immutable pilot commit exists in Git history and is an ancestor of the current final-validation branch.
- [x] Made the main Helios preflight artifact explicitly `cost_only` and removed its unreachable duplicate return; no execution mode is representable in the current runner.
- [x] Extended validation to require both the frozen one-iteration S-CORE result and non-primary multi-iteration ablation, plus submitted-free ideal/noisy control streams.

- [x] Ran the broader WSL integration-marked suite: 19 passed, 34 deselected in 157 seconds; recorded separately from the default 34-test suite.
- [x] Created the exact phase-two Helios-1E authorization artifact and shared fail-closed authorization, pilot-ancestry, cost-confidence, per-job, cumulative-budget, and independent-job identity gates.

Execution note: the Windows interpreter lacks the scientific stack. The repository's
WSL environment `.venv-qtm` has NumPy/SciPy/PySCF/qiskit-addon-sqd/CUDA-Q/CuPy and
must be used for the benchmark commands.

## Phase-three closeout and zero-HQC audit

- [x] Preserved the corrected fixed-budget phase-three state at tag `budget-sqd-phase3-7aab979`.
- [x] Confirmed the historical phase-three emulator ledger: 15 recorded jobs, 10 completed, 5 provider parsing failures, and no physical jobs in that phase-three authorization.
- [x] Repaired validity-control and invalid-sector artifacts so local control coverage, deviation distributions, and provider-control records are machine-readable.
- [x] Repaired frequency-weighted support overlap using canonical determinant keys; added excitation-rank, orbital-transition, spin-sector, and counterfactual shared/job-specific energy diagnostics.
- [x] Strengthened the package validator to parse JSON, require CSV data rows, enforce substantive coverage, validate overlap arithmetic, check failure provenance, and reject underspecified paper sections.
- [x] Synchronized STATUS.md, README.md, and this worklog with the completed emulator phases and conservative unresolved-attribution outcome.
- [ ] Chemistry-design attribution remains an explicit future decision, not a completed causal claim; no additional HQC jobs were submitted during this audit.

## H2-1 physical transfer and v3 confirmation

- [x] Closed H2-1 protocol v2 after the 25- and 50-shot discovery jobs; preserved the 53.98-HQC lifetime ledger and the zero-HQC duplicate cancellation audit.
- [x] Registered and committed protocol `h2-physical-transfer-v3-r5-confirmation` before submission, with a new-study `K=100,r=5` endpoint and exactly 50 shots per job.
- [x] Completed fresh H2-1SC costing: 21 HQC at 95% confidence for the primary and optional near-zero 50-shot circuits.
- [x] Completed zero-HQC support anatomy, determinant utility diagnostics, post-frozen classical robustness, figures, tables, and manuscript updates.
- [x] Submitted v3 confirm-01 after duplicate checks; it completed at 19.93 HQC with a support-feasible but registered-classical-stronger outcome.
- [x] Submitted exactly one next-sequential v3 confirm-02 job after a clean-tree/fresh-cost gate; it completed at 19.93 HQC with a support-feasible but registered-classical-stronger outcome.
- [x] Preserved the separate Helios-1 10-shot smoke job, which remains queued and is never pooled with H2-1 evidence.
- [x] Submitted and recovered the final predeclared v3 confirm-03 slot after the clean-tree/fresh-cost gate; it completed with a positive registered-classical excess.
- [x] Closed v3 as `R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`; the optional near-zero control was not authorized because only 1/3 jobs beat the registered comparator, and no fourth job is authorized.
