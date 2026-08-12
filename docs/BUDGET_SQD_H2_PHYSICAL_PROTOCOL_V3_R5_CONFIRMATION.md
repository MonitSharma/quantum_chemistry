# BUDGET-SQD H2-1 physical protocol v3: prospective `r=5` confirmation

Status: **prospectively registered; confirm-01 analyzed; confirm-02 submitted pending recovery**
Protocol identifier: `h2-physical-transfer-v3-r5-confirmation`
Target: **H2-1 only**
Checkpoint: [`budget-sqd-pre-v3-r5-confirmation`](../README.md)

## Scientific question

This protocol asks whether the frozen BUDGET-SQD candidate reproducibly produces
positive fixed-budget determinant utility at `K=100, r=5` across new independent
H2-1 executions, and whether that utility exceeds the strongest originally
registered matched classical continuation.

The unit of replication is one independent Nexus job. Shots are observations
within a job; they are not independent hardware replications and are never
pooled for confirmatory inference.

## Frozen definitions

- Candidate: `generation_2_hybrid_angle_3`.
- Active space: 30 electrons / 20 spatial orbitals / 40 qubits.
- Sector: `N_alpha = 15`, `N_beta = 15`.
- Scientific HUGR SHA-256:
  `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b`.
- Quantum proposal ordering: frozen measurement ordering
  (frequency descending, first-seen shot ascending, determinant integers).
- Solver: exact projected diagonalization.
- No Hamiltonian reranking, angle optimization, classical padding, fallback,
  or emulator supplementation.

## Historical endpoint distinction

The original protocol remains `K=100, r=10` primary and `K=100, r=5`
secondary. Protocol v2 established that the original `r=10` endpoint was
support-limited in both the 25-shot and 50-shot H2-1 discovery jobs. This v3
protocol does **not** rescue, redefine, or replace that historical primary
endpoint. It makes `r=5` primary only for this new prospective replication
study, motivated by the positive v2 `r=5` observations.

The v2 jobs remain exploratory/discovery evidence. V3 jobs are confirmatory
evidence and are reported separately.

## Confirmatory endpoint and classifications

For each independent job, `R5_CONFIRMATORY_SUCCESS` requires all of the
following:

1. at least five particle-valid, anchor-novel determinants are available;
2. the frozen ordering is used without fallback;
3. the final subspace has exactly 100 unique determinants;
4. `G_Q(100,5) > 0`;
5. `Delta G_registered(100,5) > 0` against the strongest frozen registered
   continuation.

Jobs with fewer than five anchor-novel determinants are classified as
`R5_SUPPORT_SHORTFALL`; their energy gain is not imputed as zero. Other job
classes are `UTILITY_NONPOSITIVE`, `REGISTERED_CLASSICAL_STRONGER`,
`TECHNICAL_FAILURE`, or `CONFIRMATORY_SUCCESS`.

The registered benchmark remains:

\[
G_Q(K,r)=E(A_{K-r})-E(A_{K-r}\cup Q_r),
\qquad
\Delta G_{registered}=G_Q-G_C^{best,registered}.
\]

Any new classical search is labelled `POST_FROZEN_ROBUSTNESS_BASELINE` and
cannot replace the registered comparator.

## Hardware and spending gate

- Device: H2-1 only; do not switch devices because H2-1 is busy.
- Primary jobs: at most three independent Nexus execute jobs.
- Shots: exactly 50 per primary job; no 100-shot rescue.
- Maximum single primary job cost: 25 HQC.
- Primary hard cap: 70 HQC incremental.
- Optional near-zero control: at most one 50-shot job and at most 25 HQC,
  only after at least two v3 jobs have positive `G_Q` and preferably positive
  registered excess, and only after a fresh cost check.
- Absolute incremental ceiling: 95 HQC.
- Default execution is dry-run. Submission requires explicit protocol, branch,
  cost, duplicate, and validator gates.

Fresh costing for the exact frozen primary and matched-depth near-zero circuit
is required before the first submission. Historical 19.93 HQC is context only,
not authorization. Jobs run sequentially: retrieve and analyze confirm-01,
then decide whether confirm-02 is still within the pre-registered gates, then
likewise for confirm-03. A technical provider failure may receive at most one
retry only after provider state and duplicate checks; a support shortfall or
negative scientific result is never retried as an outcome-improvement action.

## Required per-job artifacts

Each v3 job must preserve, without overwriting prior evidence:

- submission metadata and exact cost result;
- raw provider job/result responses;
- decoded 40-bit sample array and decoded determinant table;
- backend/status snapshot and environment metadata;
- SHA-256 hashes and the cumulative HQC ledger row;
- independent support, utility, classical-comparison, and classification data.

The v2 H2 jobs and pending Helios-1 smoke job remain separate strata. Helios is
polled read-only and is never pooled with H2-1.

## Analysis required before closeout

The v3 package must include independent-job support anatomy, exact/weighted and
class-level overlap, physical/emulator recurrence, support-accumulation curves,
prefix utility, leave-one-out and exact five-determinant Shapley diagnostics,
outlier dependence, HQC/shot efficiency, registered and post-frozen classical
comparators, search-budget and random-set diagnostics where computationally
feasible, figures, tables, a claim ledger, and a final manuscript-ready report.

No claim of quantum advantage, computational speedup, generic classical
superiority, emulator prediction, or chemistry-design causality is permitted.
