# Research programmes

Each folder is the entry point for one benchmark. The authoritative values live in
[`results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json);
the pages below explain them, show the figures and link the evidence. Historical result
directories stay at their original paths.

| Programme | Active space | Fixed-MS determinants | Best project result | Page |
|---|---|---:|---|---|
| N₂ dissociation, cc-pVDZ | CAS(14e,28o), nine bond lengths | 1.4×10¹² | DMRG `M=5000–6000` 9.5–18.8 µEh below HCI; **`D=9.5M` hybrid** 30.7–115.3 µEh below HI-VQE on 4/4 anchors (`\|X_Q\|≤0.008 µEh`) | [n2/README.md](n2/README.md) |
| [2Fe–2S] | CAS(30e,20o) | 2.4×10⁸ | −116.60560912042881 Eh exact FCI; deployable COO+Helios-2E singlet −116.60558238 Eh (+26.74 µEh); real `Helios-1` `40q` `5.68σ` phase | [2fe2s/README.md](2fe2s/README.md) |
| [4Fe–4S] | CAS(54e,36o) | 8.9×10¹⁵ | −327.24004449 Eh (`12_34 M=3000`); **`20M all-strings E_P=−327.240420`**; **`Helios-1 20M −327.236211 / −327.239355`** (`3/3` shuffles; `12M` `10/10`) | [4fe4s/README.md](4fe4s/README.md) |

Start with the [**Preprint PDF (`paper.pdf`)**](../docs/manuscript/paper.pdf) ([LaTeX source](../docs/manuscript/paper.tex)),
**project webpage** (<https://monitsharma.github.io/portfolio/work/quantum-chemistry/>),
[**Manuscript (`MANUSCRIPT.md`)**](../docs/manuscript/MANUSCRIPT.md),
[**Supplementary Info (`SUPPLEMENTARY_INFO.md`)**](../docs/manuscript/SUPPLEMENTARY_INFO.md),
[**`[4Fe–4S]` QAT Packet**](../docs/submissions/4fe4s_qat_packet.md),
[**Complete 2026 Research Report**](RESEARCH_REPORT_2026.md),
[Literature & Falsification Ledger](QUANTUM_COMPETITION.md), and the four publication figures
([Fig. 1](figures/fig1_portfolio_overview.png) · [Fig. 2](figures/fig2_fe4s4_72q_spsci.png) · [Fig. 3](figures/fig3_fe4s4_dynamics_20q36q.png) · [Fig. 4](figures/fig4_n2_hybrid_and_early_ftqc.png)).
**Permanent Real `Helios-1` Cap (`zero_new_helios1_audit.json`, `PASS`):** `30` completed jobs = **`5,073.44 HQC`** (`0` new real `Helios-1` HQC).
Historical context lives in the [4 November 2026 classical closeout](CHECKPOINT_20261104.md) and the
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
HI-VQE entries. 4Fe–4S is the flagship system, with verified `M=3000` SU(2) DMRG, bipartite-cut
Givens EMO-DMRG, real `Helios-1` `12M`/`20M` SPSCI, and `20q–36q` `M=512` spin-ligand dynamics.

The published quantum and hybrid results on all three Hamiltonians, with who reported them and
how far our retained results sit from them, are in [QUANTUM_COMPETITION.md](QUANTUM_COMPETITION.md).
The 24 November check of IBM/RIKEN's broken-symmetry SQD (arXiv:2611.04496), including a reuse of their
public hardware samples and a comment on their extrapolation, is in
[4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md](4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md).
