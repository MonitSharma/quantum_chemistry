# QAT chemistry benchmark portfolio

This repository studies classical, quantum, and hybrid algorithms for strongly correlated molecular Hamiltonians. The central question is how determinant selection, orbital representations, tensor-network compression, and quantum sampling behave when the active space is difficult but the Hamiltonian and claim boundaries are explicit.

## Start here

| Programme | Problem | Current best project result | Claim status | Next priority |
|---|---|---:|---|---|
| [2Fe-2S](research/2fe2s/) | Open-shell CAS(30e,20o), 30 electrons in 20 orbitals | `-116.60560899122787 Eh` | Certified variational; unconverged eigensolver | Ground-truth algorithm calibration |
| [N2](research/n2/) | Geometry-indexed N2/cc-pVDZ dissociation family | `-108.9187268911662 Eh` exploratory at 3.00 A | Provenance and production certification open | Freeze geometry/Hamiltonian provenance; retained-MPS analysis |
| [4Fe-4S](research/4fe4s/) | Larger open-shell CAS(54e,36o) | `-327.0724849889195 Eh` exploratory PT2 estimate | No certified project result | Build a replayable classical baseline |

The machine-readable source of truth is [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). It separates external classical and quantum/hybrid references from project results and records variational, convergence, residual, provenance, and resource metadata.

## Why these problems are difficult

The active spaces have large determinant sectors, strong correlation, basis and geometry sensitivity, and competing memory/runtime constraints. A lower energy is not automatically a certified result: the Hamiltonian identity, particle/spin sector, vector availability, Rayleigh replay, residual, and method assumptions must all be recorded.

## What has been tried

The portfolio includes FCI and selected-CI methods, HCI/TrimCI, DMRG and retained-MPS representations, orbital optimization, SQD, residual-driven selection, ML proposal studies, and quantum/hybrid sampling experiments. Results are classified as certified, exploratory, negative, diagnostic, or historical.

The main negative lesson so far is that several fixed-budget sampling and recovery designs produce too little chemically relevant support at practical determinant budgets. The 2Fe-2S full-CAS vector now provides the ground truth needed to measure why.

## Current direction

Phase 1 is closed for 2Fe-2S. Its preserved full-CAS vector is the calibration dataset for determinant-selection, compression, orbital-basis, ML-proposal, residual-sampling, and representation studies. Phase 2 moves to N2 Hamiltonian provenance and retained-MPS/representation analysis. Further 2Fe FCI convergence is deferred and optional.

## Reproducibility map

- Programme understanding: [`research/README.md`](research/README.md) and [`research/<problem>/`](research/)
- Exact current state: [`results/project_state/`](results/project_state/)
- Certified and exploratory evidence: [`results/`](results/)
- Methods and execution: [`chemistry/`](chemistry/), [`methods/`](methods/), and [`scripts/`](scripts/)
- Scientific infrastructure tests: [`tests/`](tests/)
- Historical context: [`docs/archive/`](docs/archive/)
- Repository organization and legacy mapping: [`docs/repository/`](docs/repository/)

Run the lightweight checks with:

```text
python scripts/certification/validate_project_state.py
python -m pytest -m "not integration and not optional_backend and not expensive"
```
