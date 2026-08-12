# BUDGET-SQD evidence package

This directory is the frozen result package for the BUDGET-SQD branch. Use the repository-level [results index](../../docs/RESULTS_INDEX.md) for the short interpretation and this directory for complete machine-readable artifacts.

## Reading order

1. [`FINAL_REPORT.md`](FINAL_REPORT.md) — emulator result and limitations.
2. [`CLAIM_LEDGER.md`](CLAIM_LEDGER.md) — claim-by-claim support status.
3. [`physical_h2/v2/discovery_closeout.json`](physical_h2/v2/discovery_closeout.json) — final H2-1 physical-transfer gate.
4. [`physical_h2/hqc_ledger.json`](physical_h2/hqc_ledger.json) — physical spend and job ledger.
5. [`REPRODUCIBILITY_MANIFEST.json`](REPRODUCIBILITY_MANIFEST.json) — hashes and frozen inputs.
6. [`PAPER_MANUSCRIPT_DRAFT.tex`](PAPER_MANUSCRIPT_DRAFT.tex) — manuscript draft, not a final publication.

## Evidence domains

- Emulator: `helios_1e_*`, `fixed_budget_*`, `matched_classical_*`, `independent_job_*`, and `figures/`.
- Physical H2-1: `physical_h2/`.
- Physical Helios submission/preflight: `physical_phase4/`.
- Historical diagnostics: remaining top-level artifacts unless explicitly linked by the results index.

Do not pool emulator, H2-1, and Helios physical observations. Do not treat a cost-only record as an execution result.
