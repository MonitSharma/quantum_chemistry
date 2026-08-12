# BUDGET-SQD-SCI Phase B-R restart protocol

This protocol is opened because Phase B.1 classified the historical RHF
Hamiltonian as unitarily equivalent to the canonical Tracker Hamiltonian.

- Canonical source: archived Tracker FCIDUMP, SHA-256
  `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
- Working representation: regenerated RHF basis from the full 20-orbital
  rotation; no truncation.
- Sector: CAS(30e,20o), `(Nalpha,Nbeta)=(15,15)`.
- Quantum evidence: frozen H2-1 physical samples only; no new jobs.
- Hardware: prohibited in this goal; all submission gates remain disabled.
- SCI comparisons: same absolute Hamiltonian, same deterministic solver, and
  same initial seed cardinality for quantum and classical methods.
- Primary targets: live HI-VQE `-116.6046821 Eh` and live HCI
  `-116.605425 Eh`, both Tracker references rather than exact FCI.

The restart must first certify the solver and historical seed basis. It must
record trajectories, resource accounting, survival, random controls, and
adversarial classical baselines before any hardware recommendation is made.
