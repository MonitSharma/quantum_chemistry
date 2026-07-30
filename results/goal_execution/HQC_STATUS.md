# HQC budget status

This is the human-readable summary of the append-only
[`HQC_LEDGER.csv`](HQC_LEDGER.csv). The CSV is authoritative for individual
external executions.

## Goal budget

- Declared starting emulator balance: **182,000 HQC**
- Maximum additional Helios-1E spend: **20,000 HQC**
- Minimum balance to preserve: **162,000 HQC**
- Per-job Helios-1E cap: **5,000 HQC**
- Completed additional goal spend recorded so far: **3,673.8 HQC**
- Unresolved maximum-cost commitment: **3,857.7 HQC** (`GOAL-002`)
- Minimum balance after current commitment: **174,468.5 HQC**
- Real-hardware spend: **0 HQC**
- Real hardware remains blocked pending a new explicit approval.

The 182,000-HQC starting balance is user supplied and is the smaller
defensible balance for this goal. A 2026-07-27 `qnexus 0.46.0`
`qnx.quotas.get_all()` query succeeded, but the endpoint exposes CPU-time and
database quotas only—not the Helios HQC balance. Therefore every new paid
submission is budgeted from **182,000**, never from an inferred larger account
balance.

## Pre-goal evidence

Four historical 16q Helios-1E executions are retained in the ledger so the
scientific record and total lifetime spend are not obscured:

- Predicted: **1,894 HQC**
- Maximum-cost caps: **1,988.7 HQC**
- Actual: **1,891.08 HQC**

These executions occurred before this goal charter's 182,000-HQC baseline, so
they do not count against its 20,000-HQC *additional* allowance. They do count
as project evidence and must never be resubmitted by deleting or bypassing the
original manifest.

## Append-only procedure

Before every new external execution:

1. pass the full chemistry preflight checklist;
2. obtain a Helios-1SC prediction;
3. verify `predicted * margin <= 5,000 HQC`;
4. verify cumulative actual plus all unresolved caps stays at or below
   20,000 HQC;
5. append a `planned` row before submission;
6. update that same row only with the remote job/result identifiers and actual
   cost when known—never remove an earlier execution.

If the live balance, duplicate state, hashes or cumulative cap cannot be
verified, do not submit.
