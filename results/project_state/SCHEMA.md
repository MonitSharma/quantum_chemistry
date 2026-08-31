# Canonical status contract

`CANONICAL_STATUS.json` is the only current-state index. Energies are in Hartree (Eh); `null` means that the claim is not established. Every system must carry Hamiltonian/QAT provenance, accepted external references, certified and exploratory result records, method/gate metadata, blocker/next action, and resource accounting.

Historical result directories remain immutable evidence and are referenced from the index. A value may be called certified only when its evidence includes the required replayable vector or wavefunction and a converged residual/variational check.
