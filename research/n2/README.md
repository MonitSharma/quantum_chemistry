# N2 dissociation mini research project

## Question

How do Hamiltonian provenance, orbital representations, retained-MPS compression, and matched classical/quantum methods behave as N2 is stretched through nine geometries?

## Benchmark

- Family: N2/cc-pVDZ, CAS(14e,28o)
- Geometries: 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, and 3.00 A
- Sector: `(Nalpha,Nbeta)=(7,7)`, `MS2=0`
- Each geometry has its own FCIDUMP hash; the family is not one Hamiltonian.

## Current conclusion

The geometry-indexed provenance is frozen, but there is no single replayable certified production result. The 3.00 A exploratory result is `-108.9187268911662 Eh` from TrimCI K=10k. The accepted 3.00 A external references are HCI `-108.9614962 Eh` and HI-VQE `-108.9612287 Eh`.

Phase 2 is active. Resolve the geometry/Hamiltonian identity first, then quantify retained-MPS and representation compactness before scaling a matched comparison.

## Read next

- [Status and provenance gate](STATUS.md)
- [Results and claim boundaries](RESULTS.md)
- [Methods tried](METHODS.md)
- [History and failures](HISTORY.md)
- [Current plan](PLAN.md)
- [Reproduction path](REPRODUCE.md)

## Figures

- [Overview](figures/overview.png)
- [Energy comparison](figures/energy_comparison.png)
- [Convergence](figures/convergence.png)
- [Resource scaling](figures/resource_scaling.png)
