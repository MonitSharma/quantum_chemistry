# H2-1 HF-control investigation and stop report

## Decision

The H2-1 physical-transfer campaign is stopped after the Hartree–Fock control. No discovery or replication job is authorized from the current package.

## Evidence

- Smoke transfer: 10 returned 40-bit shots, 7/10 particle-sector-valid, 2 unique valid determinants, 1 anchor-novel determinant, and 7.98 HQC actual cost.
- HF control: job `5a3607ce-662d-4513-a087-f8659e0411e1`, 100 returned 40-bit shots, and 13.6 HQC actual cost.
- HF control validity: 90/100 particle-sector-valid and 90/100 exact-HF recovery.
- Wilson 95% interval for both rates: [0.825634, 0.944771].
- All ten invalid HF shots are one Hamming bit from the HF occupation and have a one-particle sector deviation.
- Total actual campaign cost: 21.58 HQC; no duplicate provider job IDs; H2-1 remains separate from Helios strata.

## Interpretation

The HF result is intermediate under the frozen gate: the point estimate reaches 0.90, but the Wilson lower bound is below the strong-baseline threshold of 0.85. The invalid-shot structure is compatible with a mapping, compilation, measurement, or provider-level issue and does not establish chemistry-specific discovery behavior.

## Required zero-HQC investigation before any continuation

1. Verify the 40-bit classical-register layout and alpha/beta decoding against the submitted H2 circuit and provider result metadata.
2. Compare the compiled H2 control circuit and measurement operations with the frozen source/HUGR lineage.
3. Inspect provider execution, transport, and measurement metadata for the one-bit occupation deviations.
4. Re-run all local decoding and sector-count checks from the frozen raw result.
5. If the issue is resolved, amend the protocol prospectively and obtain a fresh cost estimate before submitting any job.

This report is a justified early termination of the current campaign, not a negative chemistry result.
