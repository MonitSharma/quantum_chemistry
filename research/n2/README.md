# N2 dissociation

## A. What is the problem?

This programme follows CAS(14e,28o) N2 from 0.80 A to 3.00 A. Each geometry has its own FCIDUMP and public QAT references. Lower energy is better; values are in Hartree.

## Geometry overview

| R (A) | FCIDUMP SHA | Recorded QAT HCI | Recorded QAT HI-VQE | Current retained-state energy (Eh) | Status |
|---:|---|---:|---:|---:|---|
| 0.80 | `b746f434...` | -108.6659613 | -108.6659061 | -108.665940835417 | Historical exploratory; source/replay mismatch |
| 0.90 | `3c45f4fc...` | -109.0626004 | -109.0625337 | -109.062606676067 | Retained replay verified; fixed-M solver gate passed |
| 1.00 | `1a5dcc82...` | -109.2323757 | -109.2322559 | -109.232340309789 | Historical exploratory; source/replay mismatch |
| 1.10 | `af0a4908...` | -109.2811222 | -109.2810451 | -109.281075071770 | Historical exploratory; source/replay mismatch |
| 1.20 | `56d5e824...` | -109.2685746 | -109.2684836 | -109.268516386610 | Historical exploratory; source/replay mismatch |
| 1.50 | `1a9e570d...` | -109.1285470 | -109.1284202 | -109.128458816560 | Historical exploratory; source/replay mismatch |
| 2.00 | `f36afb43...` | -108.9851887 | -108.9849804 | -108.985119562124 | Historical exploratory; source/replay mismatch |
| 2.50 | `373ed359...` | -108.9641991 | -108.9640293 | -108.964158044484 | Historical exploratory; source/replay mismatch |
| 3.00 | `ec6ce6ef...` | -108.9614962 | -108.9612287 | -108.961482845823 | Retained state audited twice; stage interrupted |

Updated 2026-10-02. [Anchor audit and claim boundaries](phase2/production/REFINEMENT_20261001_REVIEW.md). The two current anchors supersede their historical curve checkpoints. No geometry is certified as an exact ground state. Comparisons use the repository reference ledger at the same geometry; a lower finite-M energy does not prove exactness or a runtime advantage.

## Historical curve figures

These figures predate the October anchor refinement and remain historical. The current values are in the table above. The curve shows the nine geometry-matched HCI and HI-VQE references alongside the retained-checkpoint MPS replay values. The error view resolves their small differences relative to HCI. Both are generated from the canonical geometry records with [`build_n2_readme_figures.py`](../../scripts/reporting/build_n2_readme_figures.py); they are reporting figures, not new calculations.

![N₂ dissociation curve with geometry-matched reference and exploratory MPS values](figures/readme_n2_curve.svg)

![Energy error along the N₂ bond coordinate relative to HCI](figures/readme_n2_errors.svg)

The historical `5c80...` versus live `ec6ce6...` 3.00 A FCIDUMP equivalence remains unresolved. Full hashes and method/status fields are in [CANONICAL_STATUS.json](../../results/project_state/CANONICAL_STATUS.json).

## B. Benchmark definition

The nine instances use `NORB=28`, `NELEC=14`, `Nalpha=Nbeta=7`, and `MS2=0`. Their full FCIDUMP hashes are geometry-indexed in the canonical state file.

## C. Current answer

The production curve is not yet a family-wide certification. The best recorded project values and their statuses are shown in the geometry table above.

## D. What methods did we try?

The programme includes DMRG/MPS production and representation studies, selected-CI pilots, and later planned ML and quantum/hybrid comparisons. Public HCI and HI-VQE values are comparison references, not project results.

## E. What did we learn?

- Public references must be indexed by geometry, not attached only to the 3.00 A endpoint.
- Each geometry requires its own Hamiltonian hash and certification evidence.
- Dissociation changes the representation difficulty and the required bond dimension.

## F. Evidence

## Evidence

- [QAT reference manifest](../../benchmarks/reference_results/N2_QAT_REFERENCE.json)
- [Geometry records](GEOMETRIES.md)
- [Results and claim boundaries](RESULTS.md)
- [Phase 2 protocol](phase2/PHASE2_PROTOCOL.md)
