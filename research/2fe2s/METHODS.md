# 2Fe-2S methods

## Classical

- PySCF direct-spin-0 FCI/Davidson produced the retained variational vector.
- HCI, selected-CI, Dice/SHCI, ASCI/CIPSI, and TrimCI-style recovery were tested at reduced determinant budgets.
- DMRG and retained-MPS representations were used as exploratory representation and sampling inputs.

## Block2 MPS reference ladder

The server-side Block2 lane uses a fixed FCIDUMP, Fiedler ordering, and SU(2)
singlet. The M=4000 trajectory began from the certified M=2000 `KET_BEST` and
finished 10 sweeps with two consecutive stable cycles. Its terminal result is
recorded in the linked `production_result.json`; the final M=4000 state has not
been independently replayed in a fresh process. The bond dimension `M`
describes an MPS representation, not quantum resources. See the [ladder
guide](classical/BLOCK2_DMRG_LADDER.md) for Ritz-versus-direct-energy
definitions, checkpoint provenance, and Hamiltonian identity evidence.

## Quantum and hybrid

- HI-VQE and SQD references are external comparison points.
- Multiple zero-HQC and hardware-oriented sampler/recovery families were screened; none replaced the certified classical reference.

## Certification

Certification requires a fixed Hamiltonian identity, sector checks, preserved vector, independent Rayleigh quotient, residual, norm, spin, and RDM checks. See the [certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json) and [canonical status](../../results/project_state/CANONICAL_STATUS.json).


## Full-space issue #239 reproduction and continuation

- **Phase A:** exact-hash reproduction of the QAT issue #239 `direct_spin1` explicit vector on the canonical FCIDUMP; `E=−116.60560912042631 Ha`, residual `6.9016e−7 Ha`; frozen vector hash is recorded in the Phase B manifest.
- **Phase B:** max-space-64 continuation from that exact vector. Two 32-update blocks plus eight updates in block 3 gave best `E=−116.60560912042881 Ha`, residual `9.8649e−8 Ha`. The energy change is only `−2.50e−12 Ha`; residual fell about sevenfold. Fresh direct/RDM/norm/spin checks passed.
- PySCF stopped on a linearly dependent trial subspace and a fresh restart added zero updates. The residual target was not reached. B96 was not run because the required B64 stall/cap gate was not met. See the [Phase B report](../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md) and [Phase B figures](figures/davidson_phase_b_progress.png).
