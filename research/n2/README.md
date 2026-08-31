# N₂ dissociation

## A. What is the problem?

This programme follows molecular nitrogen as its bond is stretched. The benchmark uses 14 active electrons in 28 spatial orbitals, or 56 spin orbitals, in the singlet sector:

- `NORB = 28`
- `NELEC = 14`
- `Nα = Nβ = 7`, `M_S = 0`
- nine geometries from 0.80 Å through 3.00 Å

At each geometry the Hamiltonian is a separate object with its own integral file and hash. Dissociation increases static correlation, so a compact representation that works near equilibrium may fail at stretched geometries. Provenance and geometry matching therefore matter as much as the energy number.

## B. Benchmark definition

| Property | Value |
|---|---|
| Hamiltonian family | `n2_ccpvdz_geometry_family` |
| Active space | CAS(14e,28o) |
| Sector | `Nα,Nβ = 7,7`; `MS2 = 0` |
| Geometries | 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å |
| FCIDUMP hashes | Geometry-indexed in the canonical manifest |
| QAT snapshot SHA | `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e` |

## C. Current answer

There is not yet a family-wide certified result. The current promoted value is an exploratory 3.00 Å TrimCI calculation.

| Quantity | Value |
|---|---|
| Our best exploratory energy, 3.00 Å | **−108.9187268912 Ha** |
| External HCI benchmark, 3.00 Å | −108.9614962 Ha |
| Difference, ours − HCI | +42.769 mHa |
| Variational | Yes, for the selected-space result |
| Solver converged | No |
| Certified | No |
| Family-wide answer | Not established |

The next scientific gate is a geometry-indexed, replayable comparison using matched Hamiltonians and sectors. Until that exists, values from one geometry must not be presented as the answer for the whole dissociation curve.

## D. What methods did we try?

| Method | Best recorded value | Scale | Outcome |
|---|---:|---|---|
| TrimCI, `K=10k` | **−108.9187268912 Ha** | 3.00 Å selected space | Exploratory; not certified |
| DMRG/MPS pilot | −108.9612723893 Ha | `M=1000`, 3.00 Å | Historical pilot; not a family certificate |
| External HCI | −108.9614962 Ha | 3.00 Å | Accepted classical reference |
| External HI-VQE | −108.9612287 Ha | 3.00 Å | Accepted quantum/hybrid reference |
| Retained-MPS analysis | — | Representation study | Planned for Phase 2 |

## E. What did we learn?

- Every geometry needs an explicit Hamiltonian hash and provenance record.
- A 3.00 Å result cannot stand in for the nine-geometry programme.
- Dissociation makes compact representations and determinant selection more difficult.
- Classical and quantum values must be compared in the same sector and against the same integrals.
- The certified 2Fe–2S vector provides a ground-truth calibration system for the representation methods used here.

## F. Evidence

- [Canonical project state](../../results/project_state/CANONICAL_STATUS.json)
- [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Current status and provenance gate](STATUS.md)
- [Exploratory 3.00 Å result](../../results/weekend_budget_sqd/n2_3p00_k10k/result.json)
- [Results and claim boundaries](RESULTS.md)
- [Phase 2 plan](PLAN.md)
- [HPC provenance notes](../../docs/handoff/HPC_N2_PROVENANCE.md)
