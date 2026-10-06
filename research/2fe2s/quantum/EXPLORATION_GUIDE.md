# Exploring the 2Fe–2S quantum lane

Current design (2026-10-02): [Helios-1 transfer plan](HELIOS_1_TRANSFER_PLAN.md).
The October follow-up finished without an accepted crossing. The dynamical
protocol below is historical, not the current candidate plan. Paid execution
is not authorized by this guide.

This guide is a research map, not an execution authorization. It connects the
CAS(30e,20o) Hamiltonian, its classical references, and the project's proposed
quantum/SQD question.

## What problem is being represented?

The active space has 20 spatial orbitals and 30 electrons. In a spin-orbital
occupation encoding it has 40 qubits, with the target sector `N=30`,
`Nα=Nβ=15` (`M_S=0`). The corresponding fixed-`M_S` determinant space has
`C(20,15)^2 = 240,374,016` configurations. The MPS solver uses `SU(2)` spin
symmetry; a qubit bitstring that enforces particle number and `M_S=0` does not
by itself guarantee a total-spin singlet.

The active MPS workflow is pinned to the FCIDUMP SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7` and the
zero-based Fiedler ordering `[3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15]`.
Always carry that Hamiltonian identity, orbital order, electron sector, and
mapping into any quantum proposal or recovery comparison.

## What the DMRG M parameter means

`M` is the MPS bond dimension: the maximum virtual-state dimension in the
classical tensor-network representation. It is **not** a qubit count, shot
count, determinant count, or circuit depth. Increasing M improves the
classical variational representation at increased memory and runtime cost.

For a saved finite-M state, this project records two energies:

- **Ritz energy:** Block2's solver/effective-Hamiltonian estimate during a
  sweep.
- **Direct MPS energy:** normalized `<MPS|H|MPS>` evaluated on the persisted,
  post-truncation checkpoint. This is the energy attached to the saved state.

The M=1000 and M=2000 MPS checkpoints replay in fresh processes. M=4000 started
from the certified M=2000 `KET_BEST`, completed 10 sweeps, and met its two-cycle
convergence criterion. Its best direct energy is `−116.60560651330825 Eh`.
The final M=4000 checkpoint has not been independently replayed in a fresh
process. See the [MPS ladder page](../classical/BLOCK2_DMRG_LADDER.md).

## A practical SQD / sampling question

The historical dynamical protocol asks whether randomized time-evolution/Krylov proposals
add variational incremental utility beyond a shallow residual-conditioned
sampler and matched classical proposals. The [Dynamical SCI v1
protocol](../hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md) freezes the comparison and
stage gates. A useful workflow is:

1. Pin the FCIDUMP hash, orbital order, sector, qubit mapping, and observable
   conventions before generating samples.
2. Define the circuit/ansatz, shot budget, symmetry filters, bitstring-to-
   determinant decoder, deduplication rules, and stopping rule in advance.
3. Freeze the quantum sample manifest before consulting oracle-only wavefunction
   amplitudes or residual rankings.
4. Compare the same recovery procedure on a frozen classical core plus (a) the
   quantum proposals and (b) matched classical proposals. Record support size,
   sector-valid fraction, wall time, variational energy, and replay evidence.
5. Only after the primary comparison is fixed, use retained-state information
   for labeled oracle diagnostics such as coefficient recall or residual
   enrichment.

This separates “the circuit produced samples” from “the quantum proposals
added measurable utility.” The existing plan does not claim the present DMRG
calculation is quantum work.

## Start here in the repository

| Question | Read |
|---|---|
| What is certified and what remains open? | [2Fe–2S overview](../README.md), [status](../STATUS.md), and [results](../RESULTS.md) |
| What is the proposed quantum test? | [Dynamical SCI v1 protocol](../hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md) |
| What classical baselines are available? | [Block2 MPS ladder](../classical/BLOCK2_DMRG_LADDER.md), [M=2000 report](../../../results/2fe2s_dmrg_m2000_production/REPORT.md), and [core-scaling report](../../../results/2fe2s_dmrg_m2000_core_benchmark/REPORT.md) |
| Where is the Hamiltonian? | `results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump` on the server; verify the hash above |
| How do I inspect the M=4000 run on the server? | `ssh lhc-server 'cd /home/hclau/quantum_chemistry && bash scripts/status_2fe2s_dmrg_m4000.sh'` |

Large MPS/FCI vectors and Block2 scratch are not committed. The Git snapshot
contains lightweight metadata and reports only. Hardware/provider use is
forbidden during Stages 1–3 of the current protocol. The historical sentinel
does not override that boundary.

## Hamiltonian identity

The FCI certificate hash `e95634…` is reproduced by converting the DMRG
FCIDUMP (`bd6ef…`) from LF to CRLF. The reconstructed serialization compares
with exact h1, ERI, and ECORE equality at zero tolerance. Thus the quantum
exploration path and classical FCI/DMRG references use the same Hamiltonian
content. The hashes and reconciliation method are documented in the
[identity record](../../../results/2fe2s_hamiltonian_reconciliation/README.md).
