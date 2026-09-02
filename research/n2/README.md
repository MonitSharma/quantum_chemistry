# N2 dissociation

## A. What is the problem?

This programme follows CAS(14e,28o) N2 from 0.80 A to 3.00 A. Each geometry has its own FCIDUMP and public QAT references. Lower energy is better; values are in Hartree.

## Geometry overview

| R (A) | FCIDUMP SHA | QAT HCI | QAT HI-VQE | Our recorded/current | Status |
|---:|---|---:|---:|---:|---|
| 0.80 | `b746f434...` | -108.6659613 | -108.6659061 | -108.6659427338 | LIVE PARTIAL |
| 0.90 | `3c45f4fc...` | -109.0626004 | -109.0625337 | -109.0626017266 | LIVE PARTIAL |
| 1.00 | `1a5dcc82...` | -109.2323757 | -109.2322559 | -109.2323494552 | LIVE PARTIAL |
| 1.10 | `af0a4908...` | -109.2811222 | -109.2810451 | -109.2810850961 | LIVE PARTIAL |
| 1.20 | `56d5e824...` | -109.2685746 | -109.2684836 | -109.2685276493 | LIVE PARTIAL |
| 1.50 | `1a9e570d...` | -109.1285470 | -109.1284202 | -109.1283888563 | LIVE / RUNNING |
| 2.00 | `f36afb43...` | -108.9851887 | -108.9849804 | -108.9851329122 | EXPLORATORY |
| 2.50 | `373ed359...` | -108.9641991 | -108.9640293 | -108.9627323416 | HISTORICAL |
| 3.00 | `ec6ce6ef...` | -108.9614962 | -108.9612287 | -108.9614568676 | EXPLORATORY |

The QAT HCI references are issues #188-#196 and the HI-VQE references are issues #115-#123. The live values above are `latest_variational_energy` snapshots from the HPC run; they are not final retained-state energies and do not replace canonical records until replay succeeds. The active run completed its 2.00 Å stage with a partial snapshot of `-108.9851329566 Ha` and is now running 2.50 Å, currently at the partial snapshot `-108.9641089538 Ha`.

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
