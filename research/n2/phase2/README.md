# N₂ Phase 2

Phase 2 develops a reproducible classical DMRG/MPS study of the nine CAS(14e,28o)
N₂ dissociation Hamiltonians. The immediate order is provenance, retained-state
replay, representation comparison, memory characterization, and only then higher-
bond-dimension production.

## Current gate

The 3.00 Å HPC run completed naturally at `M=2000` using the live
`ec6ce6...` FCIDUMP. Its latest variational energy was `-108.96145686763388 Ha`,
with discarded weight `1.0503e-6` and peak RSS about `54.1 GiB`. It was not
converged. The historical `5c80...` FCIDUMP bytes were not found on the server,
so equivalence is not established.

The original bounded Fiedler curve is complete and independently replayed, but
all nine source/checkpoint energy-match gates failed at `1e-8 Ha`. The replay
work therefore remains exploratory and no HCI crossing is claim-ready. The
historical `5c80...` FCIDUMP bytes were not found, so equivalence to the live
`ec6ce6...` file is not established.

The DMRG driver now persists the best Ritz MPS after each sweep and reports
`persisted_checkpoint_energy`. A fresh bounded corrective run at `0.90 A` and
`3.00 A` is active with automatic replay. Neither point will be promoted until
the persisted state reproduces its recorded energy. See
[EXECUTION_AUDIT.md](EXECUTION_AUDIT.md).

## Work packages

- [Provenance](provenance/README.md)
- [Retained MPS](retained_mps/README.md)
- [Representations](representations/README.md)
- [Orbital optimization](orbital_optimization/README.md)
- [Memory](memory/README.md)
- [Production](production/README.md)
- [Certification](certification/README.md)

Primary machine-readable evidence is under `results/n2_phase2/`.
