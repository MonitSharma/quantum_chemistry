# 2Fe 2S quantum residual utility sentinel

> **Historical plan — superseded for the next mechanism experiment.** The
> authoritative plan is [Dynamical SCI v1](DYNAMICAL_SCI_V1_PROTOCOL.md), which
> makes randomized time-evolution/Krylov the primary hypothesis and this plan's
> shallow residual-conditioned sampler a static control. This document's
> proposed hardware ladder does not authorize execution; hardware/provider use
> is forbidden throughout v1 Stages 1–3. Preserve this file as historical
> context and do not use its priority or sequence to govern the v1 study.

Status: `SCIENTIFICALLY_JUSTIFIED_TO_PREPARE; PROVIDER_PREFLIGHT_REQUIRED; NO_EXECUTION_AUTHORIZED`

Implementation status: the first zero-HQC milestone is complete. [`chemistry/budget_sqd/external_residual.py`](../../../chemistry/budget_sqd/external_residual.py) now evaluates the omitted full-CAS residual from Hamiltonian-connected external determinants, and its correctness is covered by [`tests/test_budget_sqd_core.py`](../../../tests/test_budget_sqd_core.py). The new circuit builder, matched time-evolution proposal runner, and provider preflight remain future milestones.

This plan turns the recent 2Fe–2S quantum analysis into a falsifiable experiment. The goal is not to claim that Helios solves the 2Fe–2S benchmark. The goal is to test whether a small quantum sampling budget contributes useful configuration information beyond a frozen classical solver and a matched classical proposal mechanism.

## Decision

2Fe–2S is the right first scientific quantum target because the project has a retained full-CAS trial vector for the live QAT Hamiltonian and a strong independent replay/certification pipeline. This makes it possible to evaluate the quality and downstream utility of proposed determinants in detail.

The experiment is not yet ready for a provider job. Before any emulator or physical execution, the repository must contain an executable circuit, an exact resource estimate, a frozen decoder, a matched classical control, and a preregistered scoring script.

## What is and is not known

The benchmark is CAS(30e,20o), with 40 spin orbitals, 15 alpha electrons, 15 beta electrons, and an `M_S=0` determinant sector of 240,374,016 configurations. The live Hamiltonian is pinned by the FCIDUMP hash recorded in [`research/2fe2s/README.md`](../README.md) and [`results/project_state/CANONICAL_STATUS.json`](../../../results/project_state/CANONICAL_STATUS.json).

The current certified trial state has Rayleigh energy `-116.60560899122787 Ha` and independently replayed residual approximately `9.5242e-5 Ha`. It is a certified one-sided variational result, not a converged exact eigenvector or a literature-minimum claim. The retained state is nevertheless an unusually valuable calibration reference for proposal and representation studies.

Use the state as a hidden evaluation oracle, not as an input to the headline quantum experiment.

## Scientific question

Let `C` be a frozen classical selected space and let `D(Q_B)` be the output of the same frozen decoder applied to `B` quantum samples. Define the variational gain with lower energy treated as better:

```text
G_Q(B) = E(C) - E(C union D(Q_B))
```

Generate a classical proposal set with the same proposal budget and the same decoder:

```text
G_C(B) = E(C) - E(C union D(P_B))
X_Q(B) = G_Q(B) - G_C(B)
```

The primary result is `X_Q(B)`, not the final energy by itself. A non-positive result says that the quantum pathway did not add utility beyond the matched classical proposal. A positive result must repeat across independent jobs and survive all sector, replay, and resource checks before it is called incremental quantum utility.

## Prospective versus oracle-only information

### Allowed before sampling

- the live Hamiltonian and its pinned provenance;
- Hartree–Fock and other predeclared chemistry features;
- the frozen classical core `C` and its coefficients;
- the core residual computed from `C`;
- predeclared excitation, seniority, orbital-pair, and Fe/S exchange features;
- the fixed circuit family, parameters, shot ladder, decoder, and stopping rules.

### Hidden until samples are frozen

- full retained-state amplitudes outside `C`;
- exact amplitude or residual rankings used to select or tune the circuit;
- post-hoc knowledge of which sampled determinants are useful;
- any oracle-derived stopping decision or parameter update.

After the sample manifest is immutable, the retained full-CAS state may be used for diagnostics such as coefficient-weight recall and residual enrichment. Those metrics must be labelled oracle-only and must not leak into the primary score.

## Required controls

The first experiment should compare at least:

1. frozen classical core only;
2. strong-coefficient or HCI-like classical proposer;
3. residual-utility classical proposer;
4. a matched random or chemistry-stratified control;
5. the quantum sampler with the same decoder and proposal budget.

All proposal sets must be sector-valid, deduplicated, scored against the same live Hamiltonian, and passed through the same rediagonalizer. Report determinant count, valid-sector fraction, wall time, CPU/HPC cost, and any HQC cost.

## Oracle-only diagnostics

For a frozen decoded set `S`, report diagnostics that explain utility without replacing the primary metric:

```text
W_trial(S) = sum_{a in S} |c_a^trial|^2

R_capture(S) = sum_{a in S\C} |r_a|^2 / sum_{a not in C} |r_a|^2
```

Here `c_a^trial` is from the retained full-CAS trial state and `r_a` is the residual of the frozen core. These metrics are useful for post-hoc mechanism analysis, but determinant count, entropy, norm recall, or rank distributions alone do not establish quantum utility.

## Candidate architectures

### Primary: 40-qubit residual-conditioned sampler

Use a shallow, number-preserving circuit family whose orbital-pair structure is fixed from the legal residual/chemistry features. Use an ensemble of small circuits rather than one dense ansatz. The circuit must be frozen before the first physical job and must not be tuned using hidden full-CAS information.

### Secondary: half-qubit or HCI-HSQD-inspired route

Implement the half-qubit construction offline on the exact project Hamiltonian and compare it under the same matched-K protocol. Recent work reports promising reductions for 2Fe–2S, but those numbers are external evidence, not a result on this QAT Hamiltonian. The construction must pass sector, reconstruction, and matched-cost checks before it becomes a hardware candidate.

### Deferred: randomized time-evolution or Krylov sampler

SqDRIFT/Krylov-style sampling is a credible second-generation option because it changes the proposal mechanism more substantially than another static Givens/LUCJ variant. It is deferred until the shallow sentinel either succeeds or clearly fails for a mechanistic reason.

## Shot and execution ladder

The first physical tranche should be small and preregistered: 50–100 shots after provider preflight, with the exact cost capped and ledgered. The existing future-package ladder remains 100, 250, 500, and 1,000 shots for prospective offline comparisons. Do not scale because the output looks interesting; scale only after the predefined utility and replication gates pass.

The correct sequence is:

```text
freeze core and controls
        -> implement offline circuits and decoder
        -> test 20q/40q variants locally
        -> compile exact Helios program and price it
        -> preregister scoring and stop rules
        -> 50-100 shot physical sentinel
        -> replicate only if X_Q is positive and stable
        -> scale only if the replication gate passes
```

No provider, emulator, or HQC job is authorized by this document.

## Approval gates before the first physical job

1. The classical core, quantum circuit, parameters, decoder, and classical controls are immutable.
2. The hidden-oracle separation is tested by an audit or held-out execution path.
3. The offline circuit produces valid-sector samples and a deterministic sample manifest.
4. The matched classical controls and `X_Q(B)` scoring script reproduce on a fixed fixture.
5. Exact native gate counts, depth, qubit count, shot count, and HQC estimate are recorded.
6. The first tranche fits the approved budget and append-only ledger.
7. A human explicitly approves provider preflight and, separately, any physical submission.

## What would count as success

Success is not reaching the certified full-CAS energy. The minimum interesting result is a reproducible positive `X_Q(B)` at matched proposal and decoder budgets, accompanied by a physically interpretable oracle-only explanation such as residual enrichment or recovery of configurations missed by all classical controls.

Failure is also valuable. If `X_Q(B) <= 0`, the project should stop the hardware ladder and report that the tested sampler did not add incremental utility under the declared budget. That is a stronger conclusion than an underpowered hardware energy comparison.

## Scope boundaries

- Do not resume the old generic LUCJ/Givens shot campaign under a new name.
- Do not optimize against the hidden retained-state oracle.
- Do not infer utility from unique determinant count, entropy, or raw frequency alone.
- Do not call the retained state an exact FCI solution.
- Do not submit a provider job before preflight, cost prediction, and explicit approval.
- Keep N₂ reduced spaces as engineering/calibration systems only until the current retained-MPS replay gate is fixed.
- Keep 4Fe–4S on classical representation work until its current comparability and scalability blockers are resolved.

## Literature to audit in the offline phase

These papers motivate candidate mechanisms but do not validate them on the project Hamiltonian:

- [QSCI-CMP](https://arxiv.org/abs/2608.05766) — chemically motivated preselection before quantum amplification.
- [Noise-Resilient Quantum Chemistry with Half the Qubits](https://arxiv.org/abs/2602.01165) — HSQD and HCI-HSQD.
- [Cluster-Adaptive SQD](https://arxiv.org/abs/2603.09346) — cluster-specific occupation recovery for strongly correlated systems.
- [PIGen-SQD](https://arxiv.org/abs/2512.06858) — physics-informed generative amplification of sampled configurations.
- [Q-WAVE](https://arxiv.org/abs/2609.07972) — generative augmentation of hardware and classical seeds.
- [Efficient classical simulation of large-scale UCJ circuits](https://arxiv.org/abs/2607.21337) — reason not to use single-layer UCJ energy as a quantum-advantage claim.
- [SqDRIFT](https://arxiv.org/abs/2508.02578) — deferred randomized sample-based Krylov direction.

## Related repository files

- [`research/2fe2s/README.md`](../README.md) — benchmark definition and certified classical result.
- [`research/2fe2s/PLAN.md`](../PLAN.md) — phase disposition and future role.
- [`research/2fe2s/hybrid/README.md`](README.md) — hybrid-lane index.
- [`docs/quantum_residual/OFFLINE_RESIDUAL_SAMPLER_DESIGN.md`](../../../docs/quantum_residual/OFFLINE_RESIDUAL_SAMPLER_DESIGN.md) — existing residual architecture.
- [`docs/quantum_residual/FUTURE_HELIOS_EXPERIMENT_PACKAGE.md`](../../../docs/quantum_residual/FUTURE_HELIOS_EXPERIMENT_PACKAGE.md) — provider handoff and cost gate.
