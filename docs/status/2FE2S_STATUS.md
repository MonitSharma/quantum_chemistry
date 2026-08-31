# 2Fe–2S Status

**Status:** `2FE2S_QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW`
**Last updated:** 2026-08-30

## Certified classical result

The checkpoint-preserving PySCF `direct_spin0` calculation completed at the
500-cycle limit on `LHC-104-070`. Its durable CI vector passed independent
certification using a fresh Hamiltonian action on the current live QAT FCIDUMP:

```text
rho = -116.60560899122787 Eh
E0(MS=0) <= rho
```

The vector norm squared is `1.0000000000011522`, the residual norm is
`9.5242210617e-5 Eh`, `<S^2> = 0.00017474645486424348`, and the 1-RDM trace
is `29.99999999745627`. The accepted HCI reference is beaten by `0.183991
mEh`.

This is a valid one-sided variational result. The solver flag is false at the
cycle limit, so no exact, fully converged, or two-sided enclosure claim is made.

## Provenance

- FCIDUMP SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Header: `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1`
- Determinant dimension: `240,374,016`
- Execution SHA: `a451077d8e5ce9af442d3cd7746259098ba90f78`
- Durable vector SHA-256: `e748ecf8f9d94c317ed4d5430801fc4653c7bf9e6a6cf221de472f19b57876d7`

QAT issue #239 reports a different FCIDUMP hash (`bd6ef317…`), so no direct
comparison to that submission is claimed.

## Cross-check and scope

The best preserved Block2 DMRG point is `-116.6055614792 Eh` at `M=2000`,
sweep 15, with discarded weight `1.17111e-5`; its ordering relative to the
full-space FCI value is consistent. Provider calls, emulator HQC, and physical
HQC usage were zero. N₂ and 4Fe–4S were not touched by this closeout.

## Next action

The evidence is prepared for final verification. Public QAT posting, any vector
archive release, and any stronger two-sided eigenvalue claim require separate
human approval/evidence; no quantum sampling is being started.

See the complete package in [results/2fe2s_classical_closeout](../../results/2fe2s_classical_closeout/).
