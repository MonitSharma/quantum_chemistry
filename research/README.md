# Research programmes

Each folder is the entry point for one benchmark. The authoritative values live in
[`results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json);
the pages below explain them, show the figures and link the evidence. Historical result
directories stay at their original paths.

| Programme | Active space | Fixed-MS determinants | Best project result | Page |
|---|---|---:|---|---|
| N₂ dissociation, cc-pVDZ | CAS(14e,28o), nine bond lengths | 1.4×10¹² | All nine geometries 9.5–18.8 µEh below QAT HCI (DMRG M=5000–6000, project-verified) | [n2/README.md](n2/README.md) |
| [2Fe–2S] | CAS(30e,20o) | 2.4×10⁸ | −116.60560912042881 Eh exact FCI; deployable COO+Helios-2E singlet −116.60558238 Eh (+26.74 µEh) | [2fe2s/README.md](2fe2s/README.md) |
| [4Fe–4S] | CAS(54e,36o) | 8.9×10¹⁵ | −327.24004449 Eh, 12_34 DMRG M = 3000, certified (beats Li–Chan D=4000 by −0.41 mEh, BS-SQD by −4.97 mEh) | [4fe4s/README.md](4fe4s/README.md) |

Start with the [**Complete 2026 Research Report (plots, benchmarks & causal audits)**](RESEARCH_REPORT_2026.md)
and the [Literature & Falsification Ledger](QUANTUM_COMPETITION.md). Historical context lives in
the [4 November 2026 classical closeout](CHECKPOINT_20261104.md) and the
[8 October checkpoint](CHECKPOINT_20261008.md).

Every programme folder has the same documents:

| Document | Purpose |
|---|---|
| `README.md` | The problem, current answer, methods, lessons and evidence (sections A–F) |
| `STATUS.md` | Current state; the block between the CANONICAL-STATUS markers is generated from the ledger |
| `RESULTS.md` | Every recorded result with its claim boundary |
| `METHODS.md`, `PLAN.md` | What was tried, what is next, and the gates between steps |
| `HISTORY.md`, `REPRODUCE.md` | How the programme got here and how to rerun it |
| `figures/current/` | Publication figures with their plotted data (CSV) and a hash manifest |
| `classical/`, `quantum/`, `hybrid/`, `certificates/` | Lane notes |

2Fe–2S is the calibration system: its full-space vector is the ground truth used to measure
sampling and selected-CI methods. N₂ tests geometry-wide accuracy against the tracker's HCI and
HI-VQE entries. 4Fe–4S is the frontier system, where classical baselines are still being built.

The published quantum and hybrid results on all three Hamiltonians, with who reported them and
how far our retained results sit from them, are in [QUANTUM_COMPETITION.md](QUANTUM_COMPETITION.md).
The 24 November check of IBM/RIKEN's broken-symmetry SQD (arXiv:2611.04496), including a reuse of their
public hardware samples and a comment on their extrapolation, is in
[4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md](4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md).
