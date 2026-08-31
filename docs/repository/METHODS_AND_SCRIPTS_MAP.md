# Methods and scripts map

## Scope

This document separates scientific method families from problem-specific experiments. It is a classification layer, not a code migration. Existing paths remain authoritative until a later refactor has import, CLI, test, and provenance coverage.

## Method-family map

| Family | Canonical landing zone | Existing code/evidence |
|---|---|---|
| FCI | `methods/fci/` | `chemistry/validate/`; `results/2fe2s_classical_closeout/` |
| DMRG | `methods/dmrg/` | `chemistry/validate/`; `scripts/hardware/`; `scripts/overnight/` |
| Selected CI | `methods/selected_ci/` | `chemistry/budget_sqd/`; `scripts/full_trimci_coo/`; `scripts/qat_phase_b*` |
| Orbital optimization | `methods/orbital_optimization/` | `chemistry/fe2s2/`; `scripts/full_trimci_coo/` |
| SQD | `methods/sqd/` | `chemistry/sqd/`; `chemistry/auto_sqd/`; `scripts/hardware/` |
| Residual SQD | `methods/residual_sqd/` | `chemistry/budget_sqd/`; `scripts/residual_phase2/`; `scripts/quantum_residual/` |
| ML selection | `methods/ml_selection/` | `scripts/ml_proposal/`; `chemistry/screening/` |

## Benchmark-specific scripts

| Programme | Current locations | Classification |
|---|---|---|
| 2Fe–2S | `scripts/qat_phase_b1` … `scripts/qat_phase_b9`, `scripts/residual_phase2`, `scripts/ra_bsqd` | Historical/current 2Fe experiments; preserve paths |
| N₂ | `scripts/hardware/`, `scripts/overnight/`, `scripts/validation/` | Geometry and retained-MPS workflows; classify by manifest |
| 4Fe–4S | `scripts/full_trimci_coo/`, `scripts/hardware/` | Selected-CI and scale diagnostics; preserve paths |

## Operational areas

- `scripts/analysis/`: curated figures and report generation.
- `scripts/certification/`: canonical status, README generation, and validation.
- `scripts/hpc/`: HPC-specific launch or monitoring entry points.
- `scripts/legacy/`: reserved destination for future documentation-only or code migration; currently empty by design.

## Deferred refactor boundary

Do not move or rename implementation files as part of the repository presentation cleanup. A future code refactor should first add compatibility imports or wrappers, update tests and launch instructions, preserve origin SHAs, and then migrate one method family at a time.
