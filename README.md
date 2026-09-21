# Quantum Advantage Tracker Chemistry Benchmarks

Classical, quantum, and hybrid approaches to strongly correlated electronic-structure problems.

The objective is to obtain the strongest reproducible solutions to selected Quantum Advantage Tracker electronic-structure benchmarks, using classical, quantum, or hybrid methods as appropriate.

## Three benchmark systems

| Problem | Active space | Hilbert-space challenge | Current project status |
|---|---|---|---|
| **[2Fe-2S](research/2fe2s/)** | CAS(30e,20o) | 240,374,016 MS=0, MS=0 determinants | Certified variational record |
| **[N2 dissociation](research/n2/)** | CAS(14e,28o) x 9 geometries | Strong correlation grows on dissociation | Active |
| **[4Fe-4S](research/4fe4s/)** | CAS(54e,36o) | Enormous many-body space | Hard frontier |

## Current headline results

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.961456867634 | -108.961496200000 | 0.039332 | EXPLORATORY |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The table above is generated from [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). The validator rejects stale or hand-diverged values.

## Scientific approach

```text
Benchmark Hamiltonian
        |
        +-- FCI
        +-- DMRG
        +-- selected CI / TrimCI / SHCI
        +-- orbital optimization
        +-- ML determinant proposal
        +-- quantum / SQD
                |
                v
        Variational certification
```

The benchmark Hamiltonian, particle/spin sector, method, vector availability, residual, and replay evidence are recorded before a result is promoted. Exploratory, negative, diagnostic, and historical results remain visible with explicit claim boundaries.

## Navigation

- Programme review v2: [external review of the repository’s results, diagnosis, and recommended twelve-week research sequence](https://claude.ai/code/artifact/da13cb10-f6c7-4d54-b2bc-610d6c01d311)
- Project context and executive direction: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md)

- Start with the science: [`research/`](research/)
- Reproduce results: [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md)
- Inspect raw evidence: [`results/`](results/)

Additional implementation entry points are [`chemistry/`](chemistry/), [`methods/`](methods/), [`scripts/`](scripts/), and [`tests/`](tests/). Historical context is separated under [`docs/archive/`](docs/archive/).

## Current programme direction

2Fe-2S Phase 1 is closed as a certified variational record and is now the ground-truth calibration system for selection, compression, orbital-basis, ML-proposal, residual-sampling, and representation studies. Phase 2 prioritizes N2 Hamiltonian provenance and retained-MPS/representation analysis. Further 2Fe FCI convergence is deferred and optional.
