# Quantum Advantage Tracker Chemistry Benchmarks

Classical, quantum, and hybrid approaches to strongly correlated electronic-structure problems.

The objective is to obtain the strongest reproducible solutions to selected Quantum Advantage Tracker electronic-structure benchmarks, using classical, quantum, or hybrid methods as appropriate. This `main` branch is the portfolio overview; each benchmark also has a dedicated branch with its focused README and research record.

## Benchmark branches

| Problem | Active space | Main-branch research notes | Dedicated problem branch |
|---|---|---|---|
| **2Fe–2S** | CAS(30e,20o) | [Research page](research/2fe2s/) · 240,374,016 fixed-`MS=0` determinants | [Open `2fe2s`](https://github.com/MonitSharma/quantum_chemistry/tree/2fe2s) |
| **N₂ dissociation** | CAS(14e,28o) × 9 geometries | [Research page](research/n2/) · strong correlation grows on dissociation | [Open `n2`](https://github.com/MonitSharma/quantum_chemistry/tree/n2) |
| **4Fe–4S** | CAS(54e,36o) | [Research page](research/4fe4s/) · 8.86×10¹⁵ fixed-`MS=0` determinants | [Open `4fe4s`](https://github.com/MonitSharma/quantum_chemistry/tree/4fe4s) |

Each branch link opens the branch's root README. The research-page links stay
within this `main` snapshot; use the branch link for the latest
problem-specific overview.

## Current headline results

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.918726891166 | -108.961496200000 | 42.769309 | EXPLORATORY |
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

- Problem-specific work: [2Fe–2S](https://github.com/MonitSharma/quantum_chemistry/tree/2fe2s) · [N₂](https://github.com/MonitSharma/quantum_chemistry/tree/n2) · [4Fe–4S](https://github.com/MonitSharma/quantum_chemistry/tree/4fe4s)
- Start with the science: [`research/`](research/)
- Reproduce results: [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md)
- Inspect raw evidence: [`results/`](results/)

Additional implementation entry points are [`chemistry/`](chemistry/), [`methods/`](methods/), [`scripts/`](scripts/), and [`tests/`](tests/). Historical context is separated under [`docs/archive/`](docs/archive/).

## Current programme direction

2Fe-2S Phase 1 is closed as a certified variational record and is now the ground-truth calibration system for selection, compression, orbital-basis, ML-proposal, residual-sampling, and representation studies. Phase 2 prioritizes N2 Hamiltonian provenance and retained-MPS/representation analysis. Further 2Fe FCI convergence is deferred and optional.
