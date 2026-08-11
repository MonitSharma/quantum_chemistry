# Quantinuum H2-1 HF-control support query

## Subject

H2-1 40-qubit Hartree–Fock control: isolated one-bit occupation errors and result-ordering validation

## Request

We are validating a 40-qubit Hartree–Fock preparation-and-measurement control on H2-1 as part of a fixed-budget SQD hardware-transfer study. The job returned 90/100 exact HF strings; each of the ten deviations is an isolated one-bit occupation error. We have independently audited our local bit ordering and measurement map and would like to understand whether the observed pattern is consistent with H2-1 performance/calibration at execution time.

We are not asserting that there is a decoding bug and are not asking for interpretation of the quantum chemistry.

## Identifiers and execution

- Job: `5a3607ce-662d-4513-a087-f8659e0411e1`
- Circuit: `7febdef8-d828-43ce-a950-9a915cedf47f`
- Result: `cffca6c6-a913-41aa-afda-c7595df0ebab`
- Device: `H2-1`
- Requested/returned shots: `100/100`
- Qubits and measured bits: `40/40`
- Submitted: `2026-08-11T09:19:26.044710Z`
- Completed: `2026-08-11T09:26:08.181665Z`
- Actual cost: `13.6 HQC`

The captured provider metadata reports `postprocess=false`, `no_opt=true`, `allow_implicit_swaps=true`, `allow_2q_gate_rebase=false`, `leakage_detection=false`, and `simplify_initial=false`.

## Observed error locations

The expected state is 15 occupied alpha orbitals and 15 occupied beta orbitals. The canonical local map is `c0..c19 = alpha`, `c20..c39 = beta`, with result columns in increasing c-bit order. The provider payload enumerates bits `c39..c0`; reversing each formatted provider bitstring reproduces the downloaded sample multiset.

| shot index | result column | classical bit | logical qubit | sector | orbital | expected → observed | direction |
|---:|---:|---|---:|---|---:|---|---|
| 5 | 31 | c31 | 31 | beta | 11 | 1 → 0 | 1→0 |
| 6 | 30 | c30 | 30 | beta | 10 | 1 → 0 | 1→0 |
| 7 | 31 | c31 | 31 | beta | 11 | 1 → 0 | 1→0 |
| 46 | 16 | c16 | 16 | alpha | 16 | 0 → 1 | 0→1 |
| 47 | 0 | c0 | 0 | alpha | 0 | 1 → 0 | 1→0 |
| 48 | 27 | c27 | 27 | beta | 7 | 1 → 0 | 1→0 |
| 67 | 32 | c32 | 32 | beta | 12 | 1 → 0 | 1→0 |
| 71 | 29 | c29 | 29 | beta | 9 | 1 → 0 | 1→0 |
| 77 | 9 | c9 | 9 | alpha | 9 | 1 → 0 | 1→0 |
| 96 | 6 | c6 | 6 | alpha | 6 | 1 → 0 | 1→0 |

Thus there are 9 `1→0` events and 1 `0→1` event. The errors affect 9 distinct logical bits; q31 is the only repeated bit. The exact per-bit table and hashes are included in the accompanying support package.

## Questions

1. Was the observed 90/100 exact-string recovery consistent with H2-1 calibration around this execution interval?
2. Can job-time SPAM/readout information be provided for this job?
3. Do the affected measured qubits correspond to known calibration outliers?
4. Is there any relevant measurement-zone or batching behavior for this execution?
5. Is our interpretation of pytket/Nexus classical-bit ordering correct for this result format?
6. Is any provider-side permutation or postprocessing applied that is not obvious from the returned `BackendResult`/result metadata?
7. Are there relevant best practices for particle-number-preserving 40-qubit bitstring sampling on H2-1?

## Attached evidence

The local package `results/budget_sqd_2fe2s/physical_h2/provider_support_package/` contains nonsecret provider metadata, the exact one-bit error table, the canonical measurement map, circuit/lineage audits, environment versions, and SHA-256 manifests. No credentials or authentication material are included. This query is prepared for manual submission only; no support message or ticket has been sent automatically.
