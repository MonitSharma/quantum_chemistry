# 2Fe-2S — classical certification before quantum claims

## Research question

The 2Fe-2S case is an open-shell transition-metal benchmark: 30 electrons in 20 active orbitals (`30e/20o`), with the canonical QAT Hamiltonian in the `MS2=0` sector. It is the project’s strongest test of whether an apparently impressive energy can be turned into a defensible, independently checked scientific result.

The working principle is deliberately conservative: first certify the classical object, then use quantum sampling only as a bounded methods study. No new quantum run is being treated as a substitute for a missing classical reference.

## Hamiltonian and scale

| Item | Value |
|---|---:|
| Active space | 30 electrons / 20 orbitals |
| Header | `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1` |
| Determinant dimension | 240,374,016 |
| Core energy | `-8.95570250938335 Eh` |
| FCIDUMP SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |

## Energy record

| Method / run | Energy (Eh) | Interpretation |
|---|---:|---|
| Public QAT HCI reference | `-116.605425` | External comparison value |
| PySCF `direct_spin1`, 200 cycles | `-116.60553498067942` | Archived unconverged iterate |
| Block2 DMRG, `M=2000`, sweep 15 | `-116.6055614792` | Best preserved DMRG point; provisional |
| PySCF `direct_spin1`, 1000-cycle limit | `-116.60560902656542` | Historical scalar output |
| Checkpoint-preserving `direct_spin0` Rayleigh quotient | `-116.60560899122787` | Independently certified one-sided variational bound |

The scalar FCI output is approximately `0.184 mEh` below the public reference, which is encouraging but not sufficient. `direct_spin1` searches the `MS2=0` sector; it does not by itself prove a pure singlet.

## Methods tried

- PySCF direct-spin FCI, including an extended 1000-cycle attempt.
- Block2 DMRG, including a clean `M=2000` retry that preserved its best point before a memory-allocation failure.
- Orbital-optimization and bounded TrimCI/COO/SQD-related experiments recorded elsewhere in the repository.
- Quantum sampling and emulator/provider campaigns from earlier phases, retained as historical evidence but not used to claim a certified ground-state energy.

## What is established and what is not

Established: the canonical FCIDUMP was reproduced and hashed; the determinant scale and spin sector are recorded; multiple classical methods reached values below the public QAT reference; and the durable CI vector passed independent norm, trace, spin, Rayleigh-quotient, and residual checks.

Not established: an exact, fully converged eigenvalue or a two-sided enclosure. The certified vector came from a solver that stopped at its cycle limit; its independent result supports only `E₀(MS=0) ≤ ρ`. The DMRG continuation still needs a revised memory strategy.

## Certification path

The completed validation-capable run preserved a readable CI vector. Its independent audit found norm squared `1.0000000000011522`, 1-RDM trace `29.99999999745627`, residual norm `9.5242210617e-5 Eh`, and `<S²> = 0.00017474645486424348`. The defensible statement is one-sided: `E₀(MS=0) ≤ -116.60560899122787 Eh`. A two-sided interval remains optional and requires a reliable excited-state gap.

The canonical plan, including execution history and release criteria, is [2Fe2S_quantum_plan.md](../../2Fe2S_quantum_plan.md). The repository-level status is [RESEARCH_STATUS.md](../../docs/repository/RESEARCH_STATUS.md).

## Research decision

2Fe-2S is **ready for human review as a certified one-sided variational result**. It is not an exact or fully converged eigenvalue claim, and the next scientifically meaningful action is review or optional two-sided strengthening—not a larger unsupported quantum campaign.
