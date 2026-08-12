# BUDGET-SQD H2-1 Physical-Transfer Protocol — v1 historical protocol

> **Historical protocol.** Protocol v1 is frozen and closed conservatively. The prospective continuation and completed discovery results are governed by [`BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V2.md`](BUDGET_SQD_H2_PHYSICAL_PROTOCOL_V2.md) and [`BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md).

Protocol amendment version: `h2-physical-transfer-v1`  
Amendment date: `2026-08-11`  
Branch: `codex/budget-sqd-phase4-h2-physical-transfer`  
Frozen BUDGET-SQD checkpoint: `04b86c1`

## Scope and scientific question

This is a cost-gated physical-hardware transfer campaign for the frozen BUDGET-SQD [2Fe–2S] determinant-proposal circuit. The device proposes determinants; the exact classical projected solver evaluates the resulting fixed-cardinality subspace. The primary scientific endpoint remains `K=100, r=10`; `K=100, r=5` is secondary. A support shortfall is reported explicitly and is never repaired by classical padding, emulator support, Hamiltonian reranking, or another quantum job.

## Frozen inputs

- Candidate: `generation_2_hybrid_angle_3`.
- Active space: 30 electrons in 20 spatial orbitals, 40 spin orbitals/qubits.
- Sector: 15 alpha and 15 beta electrons.
- Frozen scientific HUGR lineage SHA-256: `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b`.
- Physical bit layout: classical bits `c00..c19` are alpha and `c20..c39` are beta; bit zero is the least-significant orbital.
- Primary ranking: measured frequency descending, first-seen shot ascending, then alpha and beta determinant integers ascending. This is measurement-only and contains no Hamiltonian reranking.
- Classical continuation: the frozen ASCI anchor and exact joint projected diagonalization already packaged in the repository.

The H2-compatible uploaded CircuitRef has its own serialization hash because H2-1 does not accept the frozen HUGR format. The H2 circuit is the exact supported-gate decomposition of the frozen candidate; the HUGR hash remains the scientific lineage identifier and is never replaced by the CircuitRef hash.

## H2-1 stratum amendment

The original physical target was Helios. Helios was operationally unavailable/busy when the physical smoke test was authorized. H2-1 was selected as an available Quantinuum physical processor before observing subsequent H2-1 scientific outcomes. The candidate was not reoptimized for H2-1. H2-1 is therefore a separate `hardware_stratum`, named `H2-1 physical-transfer`, and must not be pooled with emulator or future Helios physical jobs.

## Completed smoke evidence

The existing smoke job used the frozen candidate at 10 shots on H2-1. Job `6c2ebece-c382-4539-806d-14ab8889056d` returned 10 shots of 40 bits and completed at an actual cost of 7.98 HQC. Seven shots were in the `(15,15)` sector, two unique valid determinants were observed, and six shots were exact Hartree–Fock. This is successful engineering transfer but not a scientific determinant-discovery result; the small sample has no strength to establish fixed-budget chemistry utility.

## Cost and stopping policy

Safety guards are `MAX_SINGLE_PHYSICAL_JOB_HQC=50`, `MAX_STAGE_HQC=125`, and `MAX_NEW_CAMPAIGN_HQC=250`. These are hard gates, not spending targets. Every new shot count and circuit receives a fresh H2-1SC cost estimate. A costing result with no exposed confidence is recorded as confidence unavailable, never fabricated. A job is not submitted when the estimate exceeds a guard or when its scientific gate is closed.

## State machine

The campaign controller is idempotent and refuses duplicate submissions. The default next stage after the smoke is the H2-1 Hartree–Fock control. The control must be costed before submission. Its decision uses binomial uncertainty: a strong baseline requires point estimates at least 0.90 and Wilson 95% lower bounds at least 0.85 for both sector retention and exact-HF recovery; a poor baseline is flagged when the Wilson 95% upper bound is at most 0.80 for either metric; intermediate results require investigation before discovery spending.

Only a strong or explicitly cleared intermediate HF gate may permit the 25-shot primary discovery job. If 25 shots fail to provide at least five anchor-novel determinants for the secondary `r=5` endpoint, at most one 50-shot discovery job may be considered. If that also fails, stop as `PHYSICAL_SUPPORT_LIMITED_ON_H2_1`. Three independent 100-shot primary jobs are permitted only after the discovery support gate passes. Near-zero and other attribution controls are optional and require a new decision after interim analysis.

Provider failures are technical missing observations, not negative chemistry results. Raw provider responses are immutable; processed results reference raw hashes. No physical stage is queued in advance.
