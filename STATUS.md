# Project status

Canonical state:
[`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json)

The canonical JSON is the machine-readable source of truth. Human labels are defined in
[`docs/repository/SCIENTIFIC_LABELS.md`](docs/repository/SCIENTIFIC_LABELS.md).

| System | Current state | Best project result | Label | Next |
|---|---|---:|---|---|
| 2Fe–2S | `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED` | −116.605609120429 Ha | Certified variational energy | Calibrate phase measurements against the full-space reference |
| N₂ | `d2h_no_high_m_9geoms_replayed` | −108.961509747293 Ha at 3.00 Å | Nine finite-bond-dimension calculations independently replayed | Equal-HQC `[[4,2,2]]×2 + N_L=2` wins past `196 HQC`; high-`D` hybrid (`2.5M`) within `+181–680 µEh` of HI-VQE |
| 4Fe–4S | `flagship_12_34_m3000_certified` | −327.240044494658 Ha | Certified finite-bond-dimension variational energy | `32q–36q` spin+ligand GSE-TDVP locates classical wall (`drift 0.135–0.251`); benchmark `M=512` & 2nd solver before hardware |

## Programme pages

- [December 2026 Helios-1 results and proposed next experiments for N₂ and the cubane](research/QUANTUM_TRACKS_ROADMAP.md#helios-1-follow-up-on-2-december-2026)
- [2Fe–2S](research/2fe2s/STATUS.md)
- [N₂](research/n2/STATUS.md)
- [4Fe–4S](research/4fe4s/STATUS.md)

## Current interpretation

2Fe–2S has a certified one-sided variational record on the live Hamiltonian. Its eigensolver
residual is not fully converged, so no exact or two-sided FCI claim is made.

For N₂, the nine 28-orbital calculations have verified Hamiltonian equivalence and independent energy replays. The listed 3.00 Å result is a finite-bond-dimension upper bound. The Helios-1 measurements at 2.00 Å used a smaller four-orbital model with a known solution. [Classical curve and hardware results](research/n2/STATUS.md)

For 4Fe–4S the project DMRG energy is 4.97 mEh below the published IBM/RIKEN variational SQD result. Published orbital-optimized DMRG reaches −327.247036 Eh, another 6.99 mEh below our project value. Adding configurations from archived Helios-1 measurements produced no measurable gain over classical selection. The clearest hardware result is a measured change of 0.381 ± 0.082 in Fe3 spin in a 20-spin exchange model. [Energy and dynamics results](research/4fe4s/STATUS.md) · [Published DMRG comparison, supplement §4.1](https://arxiv.org/html/2601.04621v1) · [Recommended experiments](research/QUANTUM_TRACKS_ROADMAP.md#where-to-use-helios-1-next)

## Historical status

The older BUDGET-SQD campaign ledger is preserved at
[`docs/archive/legacy_budget_sqd_status.md`](docs/archive/legacy_budget_sqd_status.md).
Historical findings remain at [`docs/archive/root_legacy/FINDINGS.md`](docs/archive/root_legacy/FINDINGS.md);
current result claims live in the programme `RESULTS.md` pages.
