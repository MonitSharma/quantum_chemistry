# Dynamical selected-CI proposal study — protocol v1

**Status:** Prospective protocol design; this exact protocol was **not executed as written**. The completed offline dynamics experiments used the distinct configurations documented in the Stage 2/2b reports. Their current disposition is **NO PROMOTION**: tested dynamics did not outperform the strong classical selected-CI proposer or add fixed-budget hybrid utility. See the [quantum decision record](../../../../docs/status/2FE2S_QUANTUM_DECISION_RECORD.md) for the evidence. This document does not authorize hardware or provider use.

**Decision:** Randomized time evolution / Krylov sampling is the primary mechanism hypothesis. The shallow residual-conditioned sampler is a static quantum control. Classical selected-CI proposals are required controls. The Phase-B full-space vector is a post-hoc evaluation oracle only.

## 1. Purpose and claim boundary

Test whether a dynamical proposal mechanism supplies more **variational incremental utility** than (a) the existing shallow residual-conditioned sampler and (b) matched classical proposal methods, at the same frozen core and proposal budgets.

This is an algorithm-calibration study on a system with a strong classical reference. A positive result would support utility for the tested proposal, decoder, and budget. It would not establish classical intractability, quantum advantage, or a need for hardware. A non-positive or inconclusive result is recorded as such; the budget or metric must not be changed after seeing oracle diagnostics.

This protocol superseded the mechanism priority and experiment sequence in [`QUANTUM_SENTINEL_PLAN.md`](QUANTUM_SENTINEL_PLAN.md) **for this mechanism experiment**. That file remains historical background. Its static sampler was evaluated as a control, and its future hardware ladder was not part of Stages 1–3. The completed evidence and no-promotion disposition are summarized in the [2Fe–2S quantum decision record](../../../../docs/status/2FE2S_QUANTUM_DECISION_RECORD.md).

## 2. Frozen benchmark and study inputs

| Item | Frozen v1 choice |
|---|---|
| Hamiltonian | Canonical QAT 2Fe–2S CAS(30e,20o), `NORB=20`, `NELEC=30`, `MS2=0`; SHA-256 `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`. The equivalent LF serialization has SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; the line-ending reconciliation establishes identical integrals and core energy. No Hamiltonian edits or substitutions. |
| Electron sector | Joint determinants with `Nα=Nβ=15` (`M_S=0`); keep the same sector for every proposer and solve. Record `⟨S²⟩`; fixed `M_S=0` alone is not a singlet certificate. |
| Orbital basis and order | One basis only: the canonical Tracker FCIDUMP basis and its stored 0–19 spatial-orbital order. No orbital rotations, basis mixing, or NOCI in v1. Do not substitute the Block2 Fiedler site permutation for a molecular-orbital basis change. |
| Starting selected-CI space | Build with the current repository ASCI proposal machinery, [`generate_asci_proposals`](../../../chemistry/budget_sqd/matched_proposal_baselines.py), then rediagonalize its returned joint-determinant list with the exact joint solver. Freeze source revision, backend, settings, determinant order, coefficients, and output hashes before proposal generation. Do not use Phase-B amplitudes or any full-space oracle to construct or rank this core. |
| Initial core size | `K_C=1000` unique joint determinants. Freeze `generate_asci_proposals(k_max=1000, core_size=100, search_size=2000, n_iterations=2, seed=None)` for v1; no adaptive increase or alternate core. Any implementation-setting change requires a protocol amendment before sampling. |
| Proposal budgets | Nested `B={100,250,500,1000}` **unique, valid, joint determinants novel to the frozen core** after the frozen decoder, symmetry/sector checks, and deduplication. Record raw draws, invalid draws, duplicates, and budget shortfalls. Do not oracle-top-up a shortfall. |
| Primary proposal | Stochastic product-formula (`SqDRIFT`-style) approximations to `e^(−iHt)` with samples across a prospectively bounded time set forming the sample-based Krylov proposal pool. Start from references derived from `K_C=1000`. Dynamics is the central hypothesis. Stage 0 freezes the finite candidate time set, randomization/operator-grouping choices, step/depth limits, and development-only selection rule; final values are locked before confirmatory sampling. |
| Static quantum control | The shallow residual-conditioned sampler audited on branch `2fe2s-quantum` (reviewed tip `7c6befc1c171e8edd656de28d1378df8946d43bf`). That implementation is not present in this `2fe2s` checkout at protocol authoring. Stage 0 must pin or import its exact source and artifact hashes, parameters, and decoder. Rerun it on the frozen v1 core; old RC-HSQD results are not reused as matched-control outcomes. Its residual may be computed from the frozen core only, never from Phase B. |
| Classical controls | At minimum: a predeclared ASCI/CIPSI or residual-ranked continuation and a predeclared chemistry-stratified/random control. Select any tuned control using development data only; freeze the chosen comparator before held-out evaluation. All controls receive the same `B` cap and output validation. |
| Energy evaluator | Existing exact joint selected-space solver, [`solve_exact_joint_subspace`](../../../chemistry/budget_sqd/fixed_subspace_solver.py), applied to the identical frozen core plus each method’s decoded additions; freeze tolerance `1e−8 Eh` and `dense_limit=500` for v1. Freeze source revision and environment in the execution manifest. |
| Oracle | Phase-B explicit full-space CI vector, energy `−116.60560912042881 Eh`, residual `9.8649×10⁻⁸ Eh`, vector SHA-256 `1afb972c2f3b8e255e9f55b8a9d095b30705511b1497741e9117817b39e2f347`. **Post hoc only:** access only after all proposal/sample manifests, decoded sets, and primary selected-space energies are sealed. |
| Hardware | **Forbidden during Stages 1–3:** no provider calls, paid emulator jobs, QPU jobs, or physical hardware. Local computation allowed only within the stage gates below. Stage 3 completion does not itself authorize a later hardware study. |

The dynamical and static sampler implementations are not both present in this checkout. Stage 0 is complete only when an immutable machine-readable manifest records the pinned source and exact hashes for each, plus software/environment hashes, seeds, decoder rules, proposal-counting rules, the allowed time/randomization candidates and development-only selection rule, and resource caps. If any item cannot be frozen, stop before sampling and amend this protocol version before proceeding.

## 3. Primary outcome and analysis

For method `j` and budget `B`, let `D_j(B)` be its frozen set of up to `B` valid, unique joint determinants not already in core `C`. Let `E(S)` be the lowest variational energy returned by the frozen exact joint solver in space `S`.

```text
G_j(B) = E(C) - E(C ∪ D_j(B))
X_dyn(B) = G_dyn(B) - max(G_static(B), G_classical(B))
```

Here `G_dyn` is utility of the dynamical proposer, `G_static` is utility of the shallow residual-conditioned sampler, and `G_classical` is the best eligible matched classical control selected without held-out or oracle information. Positive `X_dyn(B)` means dynamics improves on both the static sampler and the selected classical control. Report every `G_j(B)` and `X_dyn(B)`; do not replace this paired comparison with final energy, determinant count, entropy, or support novelty alone.

Use nested budgets so each method’s `D(100)` is contained in `D(250)`, then `D(500)`, then `D(1000)` for a given replicate. Pair methods by frozen replicate/seed blocks. Use three development replicates for selecting among the predeclared dynamics candidates and classical controls, followed by seven untouched confirmatory replicates. Freeze the chosen dynamics parameters and classical comparator before generating confirmatory samples. `B=1000` is the primary endpoint; the three smaller budgets are secondary dose-response results. No held-out seed may be used for parameter, time-grid, decoder, comparator, or stopping-rule selection.

The exact joint solver’s projected residual and convergence status are required for every evaluated space. A converged projected solve is only a result within that selected space; it is not a full-space residual or ground-state error bound.

## 4. Stage gates

### Stage 0 — reconcile and freeze

1. Pin the Hamiltonian, sector, basis, orbital order, `K_C=1000` core procedure, sampler/control definitions, evaluator, budgets, oracle boundary, and resource/accounting schema from Section 2.
2. Record exact code and environment identifiers and immutable hashes for the core, source lists, parameter files, and decoder. Record which artifacts belong to this `2fe2s` checkout; do not silently import supports or seeds from a different branch.
3. Freeze a sample manifest schema and the development/confirmatory analysis plan. Commit or otherwise make the manifest immutable before Stage 1 begins.
4. Reconcile the old sentinel: it is superseded for this mechanism study, while its shallow sampler remains the static control. Preserve its historical results unchanged.

**Gate:** no Stage 1 chemistry samples until all four items are recorded. Toy correctness fixtures are allowed. No Phase-B oracle reads occur in Stage 0.

### Stage 1 — dynamics implementation and correctness (offline; proposed gate)

Implement the frozen randomized-evolution/Krylov proposal and static control locally. Establish the propagator/circuit construction against exact small-sector fixtures: phase/sign conventions, Hermiticity where applicable, electron-number and spin-sector preservation, deterministic replay from recorded seeds, and agreement with a direct small-matrix evolution within a predeclared numerical tolerance. Validate decoder, deduplication, nested-budget behavior, and the exact joint evaluator on fixed fixtures. Do not access the Phase-B vector.

**Gate:** all correctness checks pass and the immutable Stage-1 artifact manifest is complete. If the dynamical approximation, sampler, or decoder fails, repair and version the protocol before proceeding; do not tune against full-space results.

### Stage 2 — prospective proposal generation and controls (offline; proposed gate)

Freeze the `K_C=1000` core and its coefficients. Generate the three development replicates using only the finite Stage-0 dynamics candidate set; select the final dynamics settings and classical comparator using the preregistered development-only rule. Hash and freeze those settings before generating any of the seven confirmatory replicates. Apply only predeclared prospective filters. Save raw outputs, decoded joint determinants, seeds, filter outcomes, unique counts, and hashes before any Phase-B oracle access. Do not change time points, randomization, parameters, decoder, or budgets after examining held-out proposal quality.

**Gate:** every replicate has immutable method-specific proposal manifests; nested budgets and valid-sector counts reconcile; shortfalls are retained as shortfalls. If this fails, the study is not eligible for primary energy comparison.

### Stage 3 — variational comparison and post-hoc oracle analysis (offline; proposed gate)

Run the exact same joint selected-space evaluator on `C` and on each frozen `C ∪ D_j(B)`. Record energy, projected residual, convergence, final dimension, spin/particle checks, wall time, CPU time, peak memory, and proposal-generation cost. Compute `G_j(B)` and `X_dyn(B)` under the preregistered paired analysis. Seal the primary results before opening the Phase-B oracle.

Only after sealing may the Phase-B vector be used for labeled **post-hoc** diagnostics, such as coefficient-weight recall or overlap of proposals with the reference support. These diagnostics explain results; they cannot redefine the winning method, primary budget, filtering, or success criterion. Never call projected residual or oracle overlap a full-space error bound.

**Decision:** `B=1000` is a positive result only if the seven-seed paired mean `X_dyn(1000)` is positive and its preregistered one-sided 95% paired confidence interval excludes zero, with no sector, solver, provenance, or resource gate failure. Otherwise record `NO_GO` when the mean is non-positive or `INCONCLUSIVE` when uncertainty includes zero. Report all secondary budgets without promoting one post hoc. A positive decision is `GO_TO_SEPARATE_REVIEW` only; it authorizes no hardware.

## 5. Mandatory reporting and stop conditions

Report all replicates and all four budgets, including null/failed jobs, shortfalls, invalid samples, duplicate rates, selected-space sizes, paired energy gains, projected residuals, and complete costs for core construction, feature generation, proposal generation, filtering, and rediagonalization. Keep development and confirmatory results separate. Preserve static-control and classical-control results even if dynamics wins.

Stop promotion if dynamics does not show positive held-out incremental utility over both controls, if correctness/provenance gates fail, or if a result depends on post-hoc oracle information. A failed or null result is the conclusion for this frozen v1 scope; any change in core size, basis, budgets, sampler family, or primary metric requires a new protocol version.

## 6. Related records

- [Current Phase-B result and claim limits](../../../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md)
- [Canonical Hamiltonian and basis definition](../README.md)
- [FCIDUMP serialization reconciliation](../../../../results/2fe2s_hamiltonian_reconciliation/README.md)
- [Latest cross-branch review and recommendation](review_2026-09-27/REVIEW_AND_RECOMMENDATION.md)
- [Historical static sentinel](QUANTUM_SENTINEL_PLAN.md)
- [Hybrid-lane index](README.md)
