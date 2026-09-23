# Exploring the 2Fe–2S quantum lane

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
from the certified M=2000 `KET_BEST`. Its first production sweep passed the
resource gate. A timestamped progress snapshot records the first six M=4000
sweeps; the live history and checkpoint files remain on the HPC server until
the run and final replays finish. See the [MPS ladder page](../classical/BLOCK2_DMRG_LADDER.md).

## A practical SQD / sampling question

The project's planned question is whether a limited quantum proposal budget
adds useful determinant information beyond a frozen classical proposal with
the same decoder and budget. The [quantum residual-utility sentinel
plan](../hybrid/QUANTUM_SENTINEL_PLAN.md) defines that comparison and its
controls. A useful workflow is:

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
| What is the proposed quantum test? | [Residual-utility sentinel](../hybrid/QUANTUM_SENTINEL_PLAN.md) |
| What classical baselines are available? | [Block2 MPS ladder](../classical/BLOCK2_DMRG_LADDER.md), [M=2000 report](../../../results/2fe2s_dmrg_m2000_production/REPORT.md), and [core-scaling report](../../../results/2fe2s_dmrg_m2000_core_benchmark/REPORT.md) |
| Where is the Hamiltonian? | `results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump` on the server; verify the hash above |
| How do I check the active M=4000 job? | `ssh lhc-server 'cd /home/hclau/quantum_chemistry && bash scripts/status_2fe2s_dmrg_m4000.sh'` |

Large MPS/FCI vectors and Block2 scratch are not committed. The Git snapshot
contains lightweight metadata and reports only. This documentation update does
not authorize a new emulator, provider, or hardware job; follow the separate
provider-preflight and human-approval gates in the sentinel plan.

## Provenance caveat

The historical full-CAS closeout page records FCIDUMP hash
`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`, while the
current MPS ladder uses `bd6ef…`. The MPS workflow adopts the same printed
full-CAS reference energy, but this page does not assume the two byte-distinct
Hamiltonian files are identical. Treat cross-artifact MPS-to-FCI gaps as
provisional until their integral content is reconciled. The internal MPS ladder
is pinned to a single FCIDUMP and remains suitable for within-ladder trend
analysis.
