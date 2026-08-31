# Canonical status contract

`CANONICAL_STATUS.json` is the only current-state index. Energies are in Hartree (Eh); `null` means that the claim is not established. Every system must carry Hamiltonian/QAT provenance, accepted external references, certified and exploratory result records, method/gate metadata, blocker/next action, and resource accounting.

`accepted_external` always has two explicit lanes: `classical` (for HCI, TrimCI, and other classical references) and `quantum_hybrid` (for HI-VQE, SQD, and related references). Each populated lane records its `method`, `energy_eh`, source `issue`, and provenance `source`; geometry-specific records may also include `geometry_angstrom`.

Historical result directories remain immutable evidence and are referenced from the index. A value may be called certified only when its evidence includes the required replayable vector or wavefunction and a converged residual/variational check.
