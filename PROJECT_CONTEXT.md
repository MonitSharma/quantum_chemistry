# Project context and executive direction

This file is the repository-readable summary of the two supplied planning documents:

- `Thesis.docx` — the scientific thesis, claim standard, benchmark roles, predictions, and proposed Quantum Advantage Tracker entries.
- `Executive direction.docx` — the Q1 2027 objective, workstreams, budget rules, schedule, gates, and kill criteria.

It is intended to orient a new agent or researcher before they inspect the detailed reports and run experiments.

## Authority and interpretation

The DOCX files are strategic direction, not machine-readable project state. For current status, provenance, energies, hashes, and promotion decisions, use the repository sources of truth:

1. [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json)
2. [`STATUS.md`](STATUS.md)
3. The system status pages under [`research/`](research/)
4. The evidence and reports linked from those files

This summary was written against the repository at `development` HEAD `e94addf` on 2026-09-21. If this file conflicts with the canonical JSON or a newer evidence report, update this summary or follow the newer repository evidence; do not promote a claim from this file alone.

## The programme in one paragraph

The project studies strongly correlated electronic-structure benchmarks using classical, hybrid, and potentially quantum methods. The central question is not whether a QPU can produce an attractive energy, but which constraint limits each benchmark at a fixed resource budget: eigensolver convergence, representation compactness, or configuration discovery. Every promoted result must attach an independently replayable variational energy to a retained state, with Hamiltonian provenance, sector and spin checks, residual, and resource accounting.

The three benchmarks have different jobs:

| Benchmark | Role | Current repository status | Immediate direction |
|---|---|---|---|
| 2Fe–2S, CAS(30e,20o) | Ground-truth and calibration system | Certified full-space variational result; tighter numerical convergence remains open but is non-priority | Freeze production work; use the retained vector for proposal, compression, orbital, ML, and residual studies |
| N₂, CAS(14e,28o), nine geometries | Representation and convergence laboratory | Exploratory family; no certified curve because the source/checkpoint energy identity gate is not yet claim-ready | Repair and verify best-checkpoint persistence, then rerun targeted geometries and the family |
| 4Fe–4S, CAS(54e,36o) | Scalability frontier | Replayable K=10,000 selected-space result, but not a full-space or externally comparable certification | Repair the classical representation/warm-up path before considering quantum work |

## What has been completed

### Repository and certification infrastructure

The project has accumulated and preserved work from the B6, B7, B8, B9, weekend Budget-SQD, and residual-phase campaigns. The repository now includes:

- canonical project-state records and validation checks;
- Hamiltonian and FCIDUMP provenance tracking;
- retained-state and independent Rayleigh-replay workflows;
- particle-number, spin-sector, and `⟨S²⟩` checks;
- residual and resource-ledger recording;
- deterministic experiment manifests and artifact checksums;
- negative-result and no-go documentation rather than only successful runs.

The long-form historical handoff is [`docs/QUANTINUUM_BUDGET_SQD_PROJECT_HANDOFF.md`](docs/QUANTINUUM_BUDGET_SQD_PROJECT_HANDOFF.md). The current research overview is [`docs/repository/RESEARCH_STATUS.md`](docs/repository/RESEARCH_STATUS.md).

### 2Fe–2S

Phase 1 is closed as a certified variational record on the live project Hamiltonian. The repository records:

- certified energy: `-116.60560899122787 Ha`;
- preserved full-CAS state and independent Rayleigh replay;
- Hamiltonian provenance, particle-number/RDM checks, and spin validation;
- residual of approximately `9.52e-5` for the retained result;
- a claim boundary that does not call this a fully converged or literature-minimum FCI result.

The result is valuable primarily as a known reference vector. It supports matched-
subspace tests of determinant proposers, compression, orbital bases, ML selection, and residual sampling. Further record-seeking FCI work is deferred unless a separate high-memory eigensolver study becomes scientifically necessary.

### N₂

The project has a nine-geometry DMRG baseline and replay infrastructure. The recorded exploratory 3.00 Å result is `-108.96145686763388 Ha` at `M=2000` with Fiedler ordering. The geometry checkpoints replay for Hamiltonian, sector, ordering, and expectation evaluation, but the canonical status says the source-versus-retained-checkpoint energy comparison fails the `1e-8 Ha` identity gate at every geometry.

Recent repository work has added and tested best-checkpoint persistence and replay metadata. That is implementation progress, not yet a promoted scientific result. The next action remains to verify the repaired persistence path, beginning with targeted near-HCI geometries such as 0.90 Å and 3.00 Å, and then rerun the remaining family if the gate passes.

### 4Fe–4S

The best current replayable project result is a K=10,000 selected-space result at `-327.0427023211641 Ha`. It has strict replay evidence, but it remains approximately `132.298 mHa` above the external TrimCI reference and is not a full-CAS certification. Earlier DMRG attempts showed discarded weight rising with bond dimension, indicating a representation or warm-up problem rather than a simple “increase M” problem.

The next responsible step is a scalable classical selected-CI/DMRG baseline with persisted vectors, independent replay, residuals, and resource accounting. Any external comparison must first establish matching Hamiltonian, method, and scale conventions.

### Quantum and hybrid work

The project has tested and documented several classical and offline quantum ideas, including determinant selection, residual-based proposal, coherence, ML transfer, and circuit sampling. The important current conclusions are:

- the tested Givens-only family is a fermionic-Gaussian family and is structurally unsuitable for the required mixed-spin correlated support;
- residual and Hamiltonian-coupling-aware proposal are more relevant than raw frequency ranking;
- the tested offline circuit did not beat the matched classical proposer at the defined budgets;
- provider calls, emulator HQCs, and physical QPU/HQC usage remain zero in the current project ledger;
- no quantum-advantage claim is supported;
- The next 2Fe–2S mechanism experiment is governed by the offline [Dynamical SCI v1 protocol](research/2fe2s/hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md): randomized time-evolution/Krylov proposals are primary, the shallow residual-conditioned sampler is a control, and the Phase-B vector is post-hoc only. Hardware/provider use is forbidden during Stages 1–3.

The future quantum role is therefore narrow: test whether dynamics supplies useful proposals inside a matched selected-space harness. A QPU is not a direct eigensolver replacement in this programme. The older [`QUANTUM_SENTINEL_PLAN.md`](research/2fe2s/hybrid/QUANTUM_SENTINEL_PLAN.md) remains historical and is superseded for this experiment by the v1 protocol.

## Scientific thesis and claim discipline

The thesis supplied in `Thesis.docx` makes the following argument:

1. Each benchmark exposes a different bottleneck.
2. Compressibility is not accuracy: captured norm, natural occupations, or determinant recall do not substitute for rediagonalized energy, residual, spin, and resource measurements.
3. Configuration discovery is the plausible quantum-relevant bottleneck; direct variational eigensolving is not currently justified.
4. The useful experiment is a matched-subspace comparison of classical, ML, simulated-quantum, and, only if justified, hardware proposers.
5. A negative result is publishable if the comparison is fair, budgeted, and independently verifiable.

The proposed tracker entries are ordered by readiness:

- 2Fe–2S: certified full-space variational upper bound below the tracker HCI baseline, with explicit “not a new literature minimum” wording.
- N₂: nine-point variational curve only after the `1e-8 Ha` retained-state replay gate passes.
- 4Fe–4S: improved classical variational upper bound after the warm-up/representation repair.
- Proposal-quality benchmark: matched-K methods result after the common harness exists.

## Certification gates for promoted results

Every promoted result, including a hybrid result, should pass all of these gates:

1. **Hamiltonian provenance:** FCIDUMP SHA-256 is pinned and historical/live differences are explicitly reconciled.
2. **State retention:** the promoted energy belongs to a persisted state, not only to a transient sweep minimum.
3. **Independent replay:** read-only evaluation agrees to `|ΔE| < 1e-8 Ha` or the report clearly states the justified alternative and its limitation.
4. **Sector identity:** particle number, `M_S`, and `⟨S²⟩` are recorded.
5. **Residual:** `‖Hc − Ec‖` is reported beside the energy.
6. **Resource ledger:** wall time, threads, peak RSS, and for hybrid work shots/HQCs are recorded.
7. **Claim boundary:** variational upper bound, approximate result, or converged eigenvalue is named precisely.

Do not promote an energy that does not belong to a retained state, compare different Hamiltonian byte representations without saying so, compare mismatched active spaces/qubit counts, or report particle-number recovery as a substitute for spin validation.

## Executive objective and workstreams

The executive direction sets an objective of three certified tracker entries and one methods paper by the end of Q1 2027. Hardware appears in at most one entry and only if it earns its place through a matched-budget comparison.

The workstreams are:

- **A — N₂ replay repair, critical path:** make the promoted source energy correspond to the retained MPS, validate the gate, then rerun the curve.
- **B — N₂ representation study:** prioritize GAOPT ordering, then DMRG-SCF orbital optimization, then mixed precision and larger bond dimensions. Judge by energy, discarded weight, entanglement, and peak RSS at matched cost.
- **C — 4Fe–4S classical baseline:** repair the DMRG warm-up schedule on the 540 GB / 72-core node and test whether discarded weight decreases with bond dimension.
- **D1 — 2Fe proposal harness, no QPU:** compare HCI/CIPSI/ASCI, MPS-derived CSFs, ML importance, and classically simulated Hamiltonian-informed proposals through one rediagonalizer.
- **D2 — Helios confirmation arm:** run only if D1 and emulator tests show a plausible QPU-shaped gap; use time evolution, residual projection, and coupling-weighted ranking.
- **E — Papers and tracker entries:** write the Givens no-go, the certified refinement-exponent dataset, and the entries supported by the gates above.

Only A is on the critical path. C and D1 are parallel and do not require HQCs. The Givens no-go write-up can begin immediately.

## Budget and kill rules

The budget is shot-limited. The executive document estimates approximately `1.84 HQC/shot` for a 16-qubit circuit, while the 2Fe active space maps to 40 qubits and is more expensive. Therefore a full-state frequency-ranked experiment is not affordable by construction.

Operating rules:

- use the emulator for circuit design and screening;
- preflight and predict cost before every provider submission;
- keep an append-only ledger of planned and actual usage;
- treat the hardware run as one confirmation arm, not a campaign;
- defer hardware if the emulator needs more than about 1,500 shots for a stable ranking under the monthly allowance;
- spend no HQC while the classical harness is still deciding whether a quantum-shaped gap exists.

Kill criteria from the executive direction:

- If repaired N₂ geometry checks fail for a physical reason, stop the family rerun and report a solver-determinism study.
- If 4Fe–4S discarded weight still rises after the warm-up repair, cut the 2026 entry and reframe it as a representation-class question.
- If classical proposers dominate the matched-K harness, cancel D2 and publish that result.
- If the emulator needs more than the shot budget, defer hardware and state why.
- Do not add a fourth benchmark or method before the three benchmark entries are resolved.

## Suggested reading order for a new agent

1. [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md)
2. [`STATUS.md`](STATUS.md)
3. [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json)
4. The relevant system page: [`research/2fe2s/STATUS.md`](research/2fe2s/STATUS.md), [`research/n2/STATUS.md`](research/n2/STATUS.md), or [`research/4fe4s/STATUS.md`](research/4fe4s/STATUS.md)
5. [`docs/repository/RESEARCH_STATUS.md`](docs/repository/RESEARCH_STATUS.md)
6. [`docs/NEXT_PHASE_MASTER_REPORT.md`](docs/NEXT_PHASE_MASTER_REPORT.md) and the relevant evidence report
7. The scripts and tests named by the selected status page

Before running anything, confirm the current branch, working tree, live Hamiltonian hashes, resource ledger, and whether the proposed experiment is already marked HOLD, NO-GO, or deferred.

## Distinguishing the supplied instructions from the user request

The user request is to understand the two DOCX files, understand the work completed so far, and add that context to the repository as Markdown for future readers.

The supplied DOCX instructions are strategic content to preserve and interpret: the scientific thesis, target claims, workstream order, certification requirements, budget constraints, predictions, and kill criteria. They do not authorize a new experiment, a QPU submission, a tracker submission, a branch change, or a claim that contradicts the repository’s canonical state.
