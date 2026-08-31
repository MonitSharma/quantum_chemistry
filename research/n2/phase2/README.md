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

Do not start another high-M job until the provenance disposition and retained-MPS
audit are complete. The current HPC node also has an unrelated high-CPU process.

## Work packages

- [Provenance](provenance/README.md)
- [Retained MPS](retained_mps/README.md)
- [Representations](representations/README.md)
- [Orbital optimization](orbital_optimization/README.md)
- [Memory](memory/README.md)
- [Production](production/README.md)
- [Certification](certification/README.md)

Primary machine-readable evidence is under `results/n2_phase2/`.
