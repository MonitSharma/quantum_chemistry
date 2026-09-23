# 2Fe-2S methods

## Classical

- PySCF direct-spin-0 FCI/Davidson produced the retained variational vector.
- HCI, selected-CI, Dice/SHCI, ASCI/CIPSI, and TrimCI-style recovery were tested at reduced determinant budgets.
- DMRG and retained-MPS representations were used as exploratory representation and sampling inputs.

## Block2 MPS reference ladder

The server-side Block2 lane uses a fixed FCIDUMP, Fiedler ordering, and SU(2)
singlet. M=1000 and M=2000 direct persisted-MPS checkpoints have replay
records; the M=4000 trajectory began from the certified M=2000 `KET_BEST` and
is still in progress in the linked snapshot. The bond dimension `M` describes
an MPS representation, not quantum resources. See the [ladder guide](classical/BLOCK2_DMRG_LADDER.md)
for Ritz-versus-direct-energy definitions, checkpoint provenance, and the
Hamiltonian hash caveat.

## Quantum and hybrid

- HI-VQE and SQD references are external comparison points.
- Multiple zero-HQC and hardware-oriented sampler/recovery families were screened; none replaced the certified classical reference.

## Certification

Certification requires a fixed Hamiltonian identity, sector checks, preserved vector, independent Rayleigh quotient, residual, norm, spin, and RDM checks. See the [certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json) and [canonical status](../../results/project_state/CANONICAL_STATUS.json).
