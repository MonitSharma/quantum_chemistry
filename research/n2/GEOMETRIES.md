# N₂ geometry records

Completed follow-up: 2026-10-05. Current replayed energies are −109.06261017679297 Eh (0.90 Å, M3000) and −108.96148285727604 Eh (3.00 Å, M2500). The 3.00 Å retained stability gate failed; no automatic M3000 escalation occurred. See the current review at `research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md` and canonical ledger. Earlier dated sections below remain historical.

Current anchor results are summarized in the [October refinement audit](phase2/production/REFINEMENT_20261001_REVIEW.md) and [current overview](README.md). Values explicitly marked archived below remain historical.

Each section describes one Hamiltonian instance in the nine-point dissociation family. Hashes are copied from the canonical geometry manifest. Public QAT references are recorded for every geometry; a missing project value means that no promoted result is recorded.

## R = 0.80 Å

- FCIDUMP SHA-256: `b746f4343e5ebd670ea05f7346448bde00e0bc88229e8a280c3dcfe61fb75d54`
- Archived DMRG curve: `−108.6653887934 Ha` at `M=500`; discarded weight `2.2812e−6`.
- QAT HCI: `-108.6659613 Ha` ([issue #196](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/196)); QAT HI-VQE: `-108.6659061 Ha` ([issue #123](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/123)).
- Status: geometry manifest present; no production certification.

## R = 0.90 Å

- FCIDUMP SHA-256: `3c45f4fcfad72abc12c9bc450c880f23287dc714030a01f185c7581d302e61a4`
- Archived DMRG curve: `−109.0622319704 Ha` at `M=500`; discarded weight `5.0085e−6`.
- QAT HCI: `-109.0626004 Ha` ([issue #195](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/195)); QAT HI-VQE: `-109.0625337 Ha` ([issue #122](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/122)).
- Status: geometry manifest present; no production certification.

## R = 1.00 Å

- FCIDUMP SHA-256: `1a5dcc82bb07fce1e4bcd2be8f52dfb6f15ae7e202e6a3b5ca0121012d882525`
- Archived DMRG curve: `−109.2315256539 Ha` at `M=500`; discarded weight `1.2950e−5`.
- QAT HCI: `-109.2323757 Ha` ([issue #194](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/194)); QAT HI-VQE: `-109.2322559 Ha` ([issue #121](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/121)).
- Status: geometry manifest present; no production certification.

## R = 1.10 Å

- FCIDUMP SHA-256: `af0a4908868e1f69bcb552a42065282b014ba51cf28a3a404c94cc06bd8280c0`
- Archived DMRG curve: `−109.2801599652 Ha` at `M=500`; discarded weight `1.4427e−5`.
- TrimCI exploratory value: `−108.5349567395 Ha`, 10,512 reported determinants, wall time 474.33 s.
- Status: representative selected-CI pilot; no production certification.

## R = 1.20 Å

- FCIDUMP SHA-256: `56d5e824208aca5a665b3e2c2a174653b5fe85237a4ba23863d80f508a61023f`
- Archived DMRG curve: `−109.2674326858 Ha` at `M=500`; discarded weight `1.8589e−5`.
- QAT HCI: `-109.2685746 Ha` ([issue #192](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/192)); QAT HI-VQE: `-109.2684836 Ha` ([issue #119](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/119)).
- Status: geometry manifest present; no production certification.

## R = 1.50 Å

- FCIDUMP SHA-256: `1a9e570dc5b4ceefaac10eca089b4112d225d942052c4722a84481676c17d724`
- Archived DMRG curve: `−109.1268025627 Ha` at `M=500`; discarded weight `2.6360e−5`.
- TrimCI exploratory value: `−108.8564802825 Ha`, 10,512 reported determinants, wall time 81.16 s.
- Status: representative selected-CI pilot; no production certification.

## R = 2.00 Å

- FCIDUMP SHA-256: `f36afb43835798d38da75cd5fe58b873be3f359861c626a2f3fa20a06d273f2a`
- Archived DMRG curve: `−108.9833551079 Ha` at `M=500`; discarded weight `2.7451e−5`.
- A separate retained-MPS/DMRG pilot exists in the historical records and is not merged into this curve without a provenance reconciliation.
- Status: geometry-specific representation work; no production certification.

## R = 2.50 Å

- FCIDUMP SHA-256: `373ed359a9f5d5fc040a6ae9ea1fe6b163ac7e26f50d9b1e9ff383ea6a69a88e`
- Archived DMRG curve: `−108.9627323416 Ha` at `M=500`; discarded weight `1.5360e−5`.
- QAT HCI: `-108.9641991 Ha` ([issue #189](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/189)); QAT HI-VQE: `-108.9640293 Ha` ([issue #116](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/116)).
- Status: geometry manifest present; no production certification.

## R = 3.00 Å

- FCIDUMP SHA-256: `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e`
- QAT HCI: `−108.9614962 Ha`; QAT HI-VQE: `−108.9612287 Ha`.
- Current project TrimCI exploratory value: `−108.9187268912 Ha`, 10,512 reported determinants, wall time 20.61 s.
- Historical `hpc_record` DMRG/MPS value: `−108.9612723893 Ha` at `M=1000`; not converged.
- Archived curve diagnostic: `−108.9594821718 Ha` at `M=500`; discarded weight `2.6507e−5`.
- Current M2500 BEST retained-state energy: `-108.961482845823 Eh`; evaluated twice after runtime interruption; no optimizer or bond-dimension convergence claim.
- Status: interrupted-stage state validated; the historical/live FCIDUMP equivalence question remains separate from the hash-verified live-Hamiltonian run.

## Source records

- [Canonical project state](../../results/project_state/CANONICAL_STATUS.json)
- [Geometry-indexed Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Archived DMRG curve data](../../results/n2_dissociation_curve.json)
- [TrimCI 1.10 Å result](../../results/weekend_budget_sqd/n2_1p10_k10k/result.json)
- [TrimCI 1.50 Å result](../../results/weekend_budget_sqd/n2_1p50_k10k/result.json)
- [TrimCI 3.00 Å result](../../results/weekend_budget_sqd/n2_3p00_k10k/result.json)
- [3.00 Å DMRG provenance notes](../../docs/handoff/HPC_N2_PROVENANCE.md)
