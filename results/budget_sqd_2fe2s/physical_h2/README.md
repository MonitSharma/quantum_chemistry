# H2-1 physical-transfer evidence

This directory contains the complete H2-1 physical stratum. It is separate from Helios-1E emulator evidence and from the pending Helios-1 physical smoke submission.

## Final result

Protocol v2 closed after one 25-shot discovery job and one independent 50-shot extension. Both jobs produced positive `K=100,r=5` fixed-budget utility, but the primary `r=10` support requirement was not met: 5 novel determinants at 25 shots and 6 at 50 shots, versus the required 10.

Read [`../../../docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](../../../docs/BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md) for the narrative decision.

## Evidence layout

```text
controls/hf/       100-shot HF baseline and provider metadata
forensics_v1/      zero-HQC ordering, mapping, circuit, and raw-result audit
smoke/             10-shot engineering-transfer smoke package
v2/costing/        H2-1SC cost-only records
v2/discovery/      independent 25-shot and 50-shot raw/decoded analyses
hqc_ledger.*       actual HQC and job ledger
claim_audit.json   claim-level support status
validation.json    semantic package validation
```

The duplicate 50-shot submission audit is under `v2/discovery/primary_50/duplicate_submission_audit.json`; the duplicate was cancelled at 0 HQC. No 100-shot H2-1 replication was submitted.
