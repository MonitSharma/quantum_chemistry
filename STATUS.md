# Project status

Canonical state:
[`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json)

The canonical JSON is the machine-readable source of truth. Human labels are defined in
[`docs/repository/SCIENTIFIC_LABELS.md`](docs/repository/SCIENTIFIC_LABELS.md).

| System | Current state | Best project result | Label | Next |
|---|---|---:|---|---|
| 2Fe–2S | `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED` | −116.605608991228 Ha | `CERTIFIED` | Use the full-CAS vector for algorithm calibration; defer tighter FCI study |
| N₂ | `phase2_provenance_audit_complete_retained_mps_gate_pending` | −108.961456867634 Ha | `EXPLORATORY` | Audit retained 3.00 Å MPS, then run the 1.10/2.00/3.00 Å representation panel |
| 4Fe–4S | `classical_first_hold` | −327.042702321164 Ha | `VALIDATED` | Develop scalable selected-CI/DMRG representations and solver baselines |

## Programme pages

- [2Fe–2S](research/2fe2s/STATUS.md)
- [N₂](research/n2/STATUS.md)
- [4Fe–4S](research/4fe4s/STATUS.md)

## Current interpretation

2Fe–2S has a certified one-sided variational record on the live Hamiltonian. Its eigensolver
residual is not fully converged, so no exact or two-sided FCI claim is made.

N₂ is a nine-geometry family. The live-hash 3.00 Å DMRG evidence is exploratory and
unconverged; historical/live FCIDUMP equivalence is not established and no family-wide
certified curve exists.

External comparators (24 November 2026): IBM + RIKEN broken-symmetry SQD now holds the best
quantum-assisted 4Fe–4S energy, −327.235076 Eh, 4.5 mEh above the project's exploratory M = 3000 DMRG
(−327.2395754 Eh, see the programme page). See
[research/QUANTUM_COMPETITION.md](research/QUANTUM_COMPETITION.md) and
[research/4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md](research/4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md).

4Fe–4S has a replayable K=10,000 selected-space variational result, but it remains above the
external TrimCI reference and is not a full-CAS certification.

## Historical status

The older BUDGET-SQD campaign ledger is preserved at
[`docs/archive/legacy_budget_sqd_status.md`](docs/archive/legacy_budget_sqd_status.md).
Historical findings remain at [`docs/archive/root_legacy/FINDINGS.md`](docs/archive/root_legacy/FINDINGS.md);
current result claims live in the programme `RESULTS.md` pages.
