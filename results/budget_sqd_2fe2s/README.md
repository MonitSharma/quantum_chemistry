# BUDGET-SQD evidence package

This directory is the frozen result package for the BUDGET-SQD branch. Use the repository-level [results index](../../docs/RESULTS_INDEX.md) for the short interpretation and this directory for complete machine-readable artifacts.

## Reading order

1. [`FINAL_REPORT.md`](FINAL_REPORT.md) — emulator result and limitations.
2. [`CLAIM_LEDGER.md`](CLAIM_LEDGER.md) — claim-by-claim support status.
3. [`physical_h2/v2/discovery_closeout.json`](physical_h2/v2/discovery_closeout.json) — final H2-1 physical-transfer gate.
4. [`physical_h2/hqc_ledger.json`](physical_h2/hqc_ledger.json) — physical spend and job ledger.
5. [`REPRODUCIBILITY_MANIFEST.json`](REPRODUCIBILITY_MANIFEST.json) — hashes and frozen inputs.
6. [`PAPER_MANUSCRIPT_DRAFT.tex`](PAPER_MANUSCRIPT_DRAFT.tex) — manuscript draft, not a final publication.
7. [`physical_h2/v3/`](physical_h2/v3/) — prospective `r=5` confirmation protocol, zero-HQC analyses, fresh costs, figures, tables, and sequential job artifacts.
8. [`../../docs/BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md`](../../docs/BUDGET_SQD_H2_V3_CONFIRMATION_CLOSEOUT.md) — interim v3 closeout and final-report structure.

## Evidence domains

- Emulator: `helios_1e_*`, `fixed_budget_*`, `matched_classical_*`, `independent_job_*`, and `figures/`.
- Physical H2-1: `physical_h2/`.
- Physical Helios submission/preflight: `physical_phase4/`.
- H2-1 v3 confirmation: `physical_h2/v3/`; this is a new prospective stratum and must not be pooled with v2, emulator, or Helios physical evidence.
- Historical diagnostics: remaining top-level artifacts unless explicitly linked by the results index.

Do not pool emulator, H2-1, and Helios physical observations. Do not treat a cost-only record as an execution result.
