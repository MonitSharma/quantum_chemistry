# Phase 2 protocol

This protocol keeps the N₂ dissociation programme geometry-indexed and separates
provenance, representation, resource, and production claims.

## Gates

1. Validate all nine live FCIDUMP hashes and record the historical/live 3.00 Å
   disposition. The unavailable historical `5c80...` bytes cannot be treated as
   equivalent to the live `ec6ce6...` file.
2. Audit the strongest retained MPS read-only. Replay, sector, ordering, scratch,
   and checkpoint checks must pass before a new high-M calculation.
3. Run the 1.10 Å, 2.00 Å, and 3.00 Å representation panel at `M=500` with
   matched settings. Promote only informative survivors to `M=1000`.
4. Measure memory and scratch usage before forecasting any larger bond dimension.
5. Run the 3.00 Å production milestones only after the preceding gates pass.
6. Transfer the selected strategy to the panel, then allocate resources across
   the remaining six geometries according to diagnostics.

## Claim discipline

Every result records `variational`, `optimization_converged`,
`representation_converged`, and `certified` independently. A finite-M variational
energy is a one-sided bound for its Hamiltonian, not proof of eigensolver or
representation convergence. Extrapolated energies are estimates and are never
reported as variational results. A result from another FCIDUMP hash is not a
comparison unless equivalence is proved.

## Resource policy

The baseline profile is `n2_production_v1`: forward stages `M=250,500,1000,1500,2000`,
18 threads, one NUMA node, and a 100 GiB launch ceiling. Before each new stage,
use measured RSS where possible and require a safety margin. Do not launch blind
`M=2500+` stages, change several memory mechanisms at once, or overwrite a
retained checkpoint. Failed runs, logs, checkpoints, and resource records remain
part of the evidence.

## Evidence chain

Every promoted result must trace:

```text
FCIDUMP -> configuration -> execution -> retained state -> replay -> certificate -> summary
```

The canonical geometry records are in
`results/project_state/CANONICAL_STATUS.json`; compact Phase 2 evidence is in
`results/n2_phase2/`.
