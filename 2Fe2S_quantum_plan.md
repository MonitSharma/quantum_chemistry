# 2Fe–2S Classical Closeout and Quantum Plan

**Last updated:** 2026-08-30
**Current phase:** classical closeout complete; final verification; no new quantum run

The purpose of this plan is to distinguish exact FCI as a finite-model method
from the numerical status of a particular iterative run.

## Current result

The live QAT `2fe_2s_30e_20o` Hamiltonian has SHA-256
`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` and
240,374,016 determinants in the `MS2=0` sector. A PySCF `direct_spin0`
Davidson run reached its 500-cycle limit and preserved an explicit CI vector.

Independent fresh Hamiltonian action gives:

```text
rho = -116.60560899122787 Eh
E0(MS=0) <= rho
```

The vector certificate passed: norm² `1.0000000000011522`, residual
`9.5242210617e-5 Eh`, `<S²> = 0.00017474645486424348`, and 1-RDM trace
`29.99999999745627`. The accepted QAT HCI reference is beaten by `0.183991
mEh`.

## What “exact classically” means here

FCI is exact for the specified finite active-space Hamiltonian in principle:
it spans the complete determinant space of that model. In practice, our run
used an iterative Davidson eigensolver and stopped at the cycle cap, so its
convergence flag is false. We therefore have a certified variational upper
bound, not a fully converged numerical eigenvalue.

Reaching numerical FCI convergence would require continuing from the preserved
vector/checkpoint until the residual and energy-change tolerances pass, or
establishing a justified two-sided enclosure. That is optional and is not
needed for the current Claim A.

## Evidence package

See [FINDINGS.md](FINDINGS.md), [FINDINGS.json](FINDINGS.json), and the
[closeout package](results/2fe2s_classical_closeout/). The durable vector is
not committed to Git; its path and SHA-256 are recorded in
`FCI_VECTOR_MANIFEST.json`. QAT issue #239 reports a different FCIDUMP hash,
so no direct comparison to that result is claimed.

## Closed work and next action

The 2Fe–2S quantum record-seeking/sampling track is closed. No Quantinuum,
emulator, or provider calls were used in this closeout. N₂ and 4Fe–4S were not
touched. The next action is final verification of the prepared QAT submission
draft; public posting is not automatic.
