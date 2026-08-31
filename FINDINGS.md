# 2Fe–2S Classical Closeout Findings

**Status:** `2FE2S_QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW`

## Result

For the current live QAT `2Fe–2S (30e,20o)` FCIDUMP
(`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`), a
saved normalized CI vector gives an independently reconstructed Rayleigh
quotient of:

```text
rho = -116.60560899122787 Eh
```

Thus the defensible Claim A is:

> In the specified `MS2=0` sector, `E0 <= rho = -116.60560899122787 Eh`.

This is `0.183991 mEh` below the accepted QAT HCI reference
`-116.605425 Eh`. It is a variational upper bound, not a claim of an exact
or fully converged eigenvalue.

## Independent certificate

- Solver: PySCF `direct_spin0`, 499 Davidson cycles, `max_space=14`
- Sector: `NORB=20`, `NELEC=30`, `MS2=0`, `(Nalpha,Nbeta)=(15,15)`
- Determinants: `240,374,016`
- Vector: `15504 x 15504` float64, `1,922,992,128` bytes
- Vector SHA-256: `e748ecf8f9d94c317ed4d5430801fc4653c7bf9e6a6cf221de472f19b57876d7`
- Norm squared: `1.0000000000011522`
- Fresh residual norm: `9.5242210617e-5 Eh`
- `<S²>`: `0.00017474645486424348`; multiplicity `1.0003494318584167`
- 1-RDM trace: `29.99999999745627`
- Certificate status: `PASS`

The solver’s internal convergence flag is false at the cycle limit. This does
not invalidate Claim A because the reported energy is independently computed
from the normalized vector as a Rayleigh quotient.

## Provenance and comparison

The production FCIDUMP matches the current live QAT hash. QAT issue #239
reports `-116.60560912042631 Eh` but identifies a different FCIDUMP hash
(`bd6ef317…`); it is therefore not treated as a directly matched comparator.
The best preserved Block2 DMRG point is `-116.6055614792 Eh` at `M=2000`,
sweep 15, with discarded weight `1.17111e-5`; its ordering relative to the
full-space FCI Rayleigh quotient is consistent.

## Resources and scope

The run used 18 physical threads on NUMA node 3 of `LHC-104-070`, with peak
RSS `71,880,097,792` bytes and wall time `28,627.55 s`. Provider calls,
emulator HQC, and physical HQC usage were all zero. N₂ and 4Fe–4S campaigns
were not touched. The CI vector is stored durably on HPC and is intentionally
not committed to Git.

## Claim discipline

Allowed: the one-sided variational bound above. Not claimed: exact eigenvalue,
fully converged FCI, a two-sided error bar, quantum advantage, or a global
molecular ground state across all spin/symmetry sectors. Public QAT posting
remains a human-review action.

See the complete machine-readable package in
`results/2fe2s_classical_closeout/`.
