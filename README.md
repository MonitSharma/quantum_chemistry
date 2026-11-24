# Quantum chemistry benchmark programmes

Classical reference calculations for three strongly correlated benchmarks tracked by the
[Quantum Advantage Tracker](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io)
(QAT): the N₂ dissociation curve, the [2Fe–2S] cluster and the [4Fe–4S] cubane. Each programme
asks what a classical method can certify on the tracker's own Hamiltonian, so that any quantum or
hybrid result is judged against a matched, replayable classical baseline. Energies are in
hartree (Eh); lower is better.

| Programme | Active space | Best project result | Against the tracker | State (classical closeout, 4 November 2026) |
|---|---|---|---|---|
| [N₂, cc-pVDZ, nine bond lengths](research/n2/README.md) | CAS(14e,28o) | SU(2) DMRG, D2h natural orbitals, M = 4000–5000, replayed | All nine geometries **0.6–15.9 µEh below QAT HCI** | Curve complete; convergence and tensor-equivalence claims open |
| [2Fe–2S](research/2fe2s/README.md) | CAS(30e,20o) | Full-space Davidson vector **−116.60560912042881 Eh**, residual 9.9×10⁻⁸ Eh | 0.93 mEh below QAT HI-VQE | Classical record certified; product-space vectors retained and replayed |
| [4Fe–4S](research/4fe4s/README.md) | CAS(54e,36o) | SU(2) DMRG, localized orbitals, M = 3000, **−327.2395754 Eh**, replayed | **64.6 mEh below QAT TrimCI** | Gates G1 and G3 met; G2 deferred |

"Replayed" means the stored wavefunction was reloaded in a fresh process and its energy
recomputed from the written integrals; every replay above agrees with the source to better than
10⁻¹² Eh. None of these finite-M or finite-space energies is a converged ground-state limit.

**Classical work closed at the [4 November 2026 checkpoint](research/CHECKPOINT_20261104.md)**:
what each classical reference is, how far to trust it, which audit items are open, and what the
quantum programme inherits. The earlier [8 October checkpoint](research/CHECKPOINT_20261008.md)
remains as the reading guide to the campaigns.

## N₂ dissociation

![N2 energies against the QAT HCI and HI-VQE references](research/n2/figures/current/n2_curve_vs_tracker.png)

Switching from canonical to D2h natural orbitals moved every geometry from 13–88 µEh above HCI
to below it at the same bond dimension. The 1.50 Å point needed a second, refined set of natural
orbitals. Energies still fall 5–21 µEh between M = 3000 and 4000, so the next step is a
per-geometry convergence claim. [Programme page](research/n2/README.md) ·
[Campaign records](results/server_campaigns_20261006/README.md)

## 2Fe–2S

![2Fe-2S error against determinant count](research/2fe2s/figures/current/fe2s2_truth_curve.png)

The deployable record is the Arm A singlet, −116.6053717 Eh (+0.24 mEh above the full-space answer
at 7.85 M determinants), 0.59 mEh below the best HI-VQE value and well ahead of IBM/RIKEN BS-SQD
(+1.65 mEh at 210 M determinants). With the exact full-space vector in hand, the project also measured how many alpha/beta strings an
ideal selection needs: in natural orbitals it passes the HI-VQE entry at 7,000 strings per spin
(49 million determinants). A classical ladder with no knowledge of the answer is still 0.11 mEh
short at 9,000 strings, and the same ideal selection in canonical orbitals is 11.5 mEh short at
7,000. That ladder is the matched control for any sampler. The selected-space vectors are now
retained and replayed: none is both a physical eigenvector and a singlet (residual < 10⁻⁷ Eh with
|S²| < 10⁻⁵), so the 7,000-string crossing is an energy statement, not a singlet result.
[Programme page](research/2fe2s/README.md) · [Vector replays](results/server_campaigns_20261104/README.md)

## 4Fe–4S

![4Fe-4S energy landscape](research/4fe4s/figures/current/fe4s4_energy_landscape.png)

Localized orbitals were the missing ingredient: the same DMRG in the tracker's canonical
orbitals stays trapped 390–1,000 mEh higher. The replayed M = 3000 state is 64.6 mEh below the
QAT TrimCI entry, matches Li–Chan DMRG at D = 4,000, and is 7.5 mEh above the best published
finite value. It is 4.5 mEh below the best quantum-assisted entry, IBM/RIKEN broken-symmetry SQD
(−327.235076 Eh, 24 November check: [note](research/4fe4s/hybrid/BS_SQD_LITERATURE_NOTE.md)). The raw
in-sector hardware strings and rank-matched controls yield similar small-subspace energies. The DMRG
state sits in the Fe1–Fe2 / Fe3–Fe4 coupling; the 2.4 and 5.1 mEh gaps to the other
pairings are provisional, since two runs in the same coupling differ by 7.4 mEh. [Programme page](research/4fe4s/README.md) · [Plan](research/4fe4s/PLAN.md) ·
[Pre-run experiments](research/4fe4s/prerun/README.md)

## Repository layout

| Path | Contents |
|---|---|
| [`research/`](research/README.md) | One folder per programme: README, STATUS, RESULTS, METHODS, PLAN, HISTORY, REPRODUCE, figures |
| [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json) | The authoritative ledger of project results, references and provenance |
| [`results/server_campaigns_20261006/`](results/server_campaigns_20261006/README.md) | Records of the 6–7 October server campaigns |
| [`scripts/server/`](scripts/server/) | Resumable nohup workers, replays and launchers for the SMU server |
| [`scripts/reporting/`](scripts/reporting/) | Ledger harvest, figure builders and page generators |
| [`chemistry/`](chemistry/), [`methods/`](methods/README.md) | Shared scientific implementations |
| [`benchmarks/`](benchmarks/) | Tracker Hamiltonians and reference values with hashes |

Rebuild the figures with `python scripts/reporting/build_programme_figures.py` (matplotlib) and
the status pages with `python scripts/reporting/build_system_pages.py` and
`python scripts/certification/generate_readme.py`. Server work follows the
[access guide](docs/server/SMU_SERVER_ACCESS.md) and [agent instructions](AGENTS.md).

## Navigation

[Canonical status](results/project_state/CANONICAL_STATUS.json) · [Programme index](research/README.md) · [Reproducibility](REPRODUCIBILITY.md) · [Results index](docs/RESULTS_INDEX.md) · [Shared methods](methods/README.md) · [Scripts](scripts/README.md)

## Canonical headline index

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605609120429 | -116.605425000000 | -0.184120 | CERTIFIED |
| N2 3.00 A | -108.961505115258 | -108.961496200000 | -0.008915 | VALIDATED |
| 4Fe-4S | -327.239575438969 | -327.175000000000 | -64.575439 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The table is generated from the canonical ledger. VALIDATED means a retained state with a
matching independent replay; CERTIFIED adds the full-space residual evidence documented for
2Fe–2S. The classical reference is QAT HCI for N₂ and 2Fe–2S and QAT TrimCI for 4Fe–4S.
