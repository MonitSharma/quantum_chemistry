# Quantum chemistry benchmark programmes

Classical reference calculations for three strongly correlated benchmarks tracked by the
[Quantum Advantage Tracker](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io)
(QAT): the N₂ dissociation curve, the [2Fe–2S] cluster and the [4Fe–4S] cubane. Each programme
asks what a classical method can certify on the tracker's own Hamiltonian, so that any quantum or
hybrid result is judged against a matched, replayable classical baseline. Energies are in
hartree (Eh); lower is better.

| Programme | Active space | Best project result | Against the tracker | State (25 December 2026 — 8 new audits passed, `0` new real `Helios-1` HQC) |
|---|---|---|---|---|
| [N₂, cc-pVDZ, nine bond lengths](research/n2/README.md) | CAS(14e,28o) | SU(2) DMRG `M=5000–6000`; deployable **`D=9.5M` hybrid** (`max_open=12`) | DMRG **9.5–18.8 µEh below HCI**; **`D=9.5M` hybrid `-30.65` to `-115.27 µEh` below HI-VQE on 4/4 anchors** (`\|X_Q\|≤0.008 µEh`) | **PASS (`n2_high_d_hybrid_CERT`, `n2_early_ftqc_helios1e_CERT`):** 9/9 curve + `D=9.5M` + `37` `Helios-1SC` quotes (`7,702 HQC`) |
| [2Fe–2S](research/2fe2s/README.md) | CAS(30e,20o) | Full-space Davidson **−116.60560912 Eh**; deployable COO+`Helios-2E` singlet **−116.60558238 Eh** (`10.0M` dets, `+26.74 µEh`) | Deployable hybrid **0.157 mEh below HCI**, **0.803 mEh below HI-VQE**, **1.618 mEh below BS-SQD** | **Verified + Track A2 `40q` `5.68σ` real `Helios-1` phase interference** (`317.90 HQC`, within permanent cap) |
| [4Fe–4S](research/4fe4s/README.md) | CAS(54e,36o) | `12_34` SU(2) DMRG `M=3000` **−327.24004449 Eh**; **`20M` `all-strings` `E_P=−327.240420 Eh`**; **`Helios-1` `20M` `−327.236211 / −327.239355 Eh`** | DMRG **65.0 mEh below TrimCI**; `Helios-1 20M` **`−1.135 mEh` vs IBM/RIKEN, `−2.495 mEh` vs PrOSCI `3M`, `+40 µEh` vs IBM/RIKEN `D=4000` DMRG** | **ALL 8/8 PASS:** `20M` 6/6 (`dE≤4.04e-12`), Givens EMO `M=1000 v2`, `TDVP v3 M=512` `32q/36q` (`S_max=5.533`), `[[74,72,2]]` diag |

The research team ran the checks reported in this table on the SMU server. Each project audit records which checks passed.

"Replayed" means the stored wavefunction was reloaded in a fresh process and its energy
recomputed from the written integrals; every replay above agrees with the source to better than
10⁻¹² Eh. None of these finite-M or finite-space energies is a converged ground-state limit.

**Start here:** [**Manuscript Draft (`MANUSCRIPT.md`)**](docs/manuscript/MANUSCRIPT.md) ·
[**Supplementary Information (`SUPPLEMENTARY_INFO.md`)**](docs/manuscript/SUPPLEMENTARY_INFO.md) ·
[**`[4Fe-4S]` QAT Submission Packet**](docs/submissions/4fe4s_qat_packet.md) ·
[**Complete 2026 Research Report**](research/RESEARCH_REPORT_2026.md) ·
[Phase-2 Quantum Tracks Roadmap](research/QUANTUM_TRACKS_ROADMAP.md) ·
[Literature & Falsification Ledger](research/QUANTUM_COMPETITION.md) ·
[Audit Certificates (`results/audits/`)](results/audits/).

**Permanent Real `Helios-1` Cap (`zero_new_helios1_audit.json`, `PASS`):** `30` completed jobs = **`5,073.44 HQC`** (`29` Dec 1–2 jobs = `4,736.24 HQC` + `1` Dec 24 `72q SPSCI` job `baec4515-c7f4-4959-838a-9391c104fcc6` = `337.20 HQC`; **`0` new real `Helios-1` HQC** spent since baseline). `Helios-1E`, `Helios-2E`, `SelenePlus` (`0.0 HQC`), `Helios-1SC` quotes (`0.0 HQC`), and local calibrated Monte Carlo runs are strictly separated.

## Phase-2 Real Quantinuum `Helios-1` Hardware & Frontier Tracks

![Track A real Quantinuum Helios-1 hardware verification](research/figures/track_a_real_helios1_hardware.png)

- **Track A — Real 98-Qubit $^{137}\text{Ba}^+$ `Helios-1` Hardware (`648.80 HQC`, `500` exact shots each; [`track_a_real_helios1_CERT.md`](results/audits/track_a_real_helios1_CERT.md)):**
  - **72q `[4Fe–4S]` (`330.90 HQC`):** **`78.80%` (`394/500`)** joint `(27,27)` survival — **`8,383×` cleaner than `ibm_kingston` (`0.0094%`)** and cleaner than `Helios-2E` (`74.0%`), directly recovering the `Fe1–Fe2 | Fe3–Fe4` dimer pairing (`+8.57` vs `-8.66`, `-8.93`).
  - **40q `[2Fe–2S]` (`317.90 HQC`, `228 RZZ + 3 CX`, zero ancillas):** **`5.68σ` (`> 5σ`) experimental detection** of coherent quantum phase interference (`2 Im(c_HF^* c_Dk) = +0.1180 ± 0.0208`, `3.11×` contrast, `72.5%` visibility, **`99.40%`** 20q core spectator survival).
- **Track B — Real `Helios-1` 20q `[4Fe–4S]` Real-Time Spin-Quench Dynamics (`418.40 HQC`, `4/4 PASS`; [`bundle_a_tracks_bc_real_helios1_CERT.md`](results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):** Exact bipartite entropy explodes `S_cut: 0.00 → 4.337 nats` (`M_req: 1 → 744`), while real `Helios-1` resolves full Fe1 spin inversion & Fe2 demagnetization out to **`288` native `RZZ` gates** with **`88.5%–97.5%` `S_z=0` survival** (`MAE = 0.027–0.050`).
- **Track C — Real `Helios-1` Early-FTQC `[[4,2,2]] × 2` Stretched `N₂` (`817.40 HQC`, `12/12 PASS`; [`bundle_a_tracks_bc_real_helios1_CERT.md`](results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):** At `m = 0`, real `Helios-1` physical `4q` hits **`+0.78 mEh`** above exact FCI (**`< 1.6 mEh` chemical accuracy** on `-252.8 mEh` static correlation!). At `m = 3`, free terminal `ZZZZ`/`XXXX`/`YYYY` stabilizer post-selection cuts raw logical error **`2.76×` (`+92.4 → +33.5 mEh`, `87.4%–92.8%` survival)** and yields **`3.09×` lower error per 2Q gate** (`0.26` vs `0.81 mEh/2Q`), empirically quantifying the exact overhead-vs-suppression boundary where mid-circuit flag checks are needed for net break-even.

## N₂ dissociation

![N2 energies against the QAT HCI and HI-VQE references](research/n2/figures/current/n2_curve_vs_tracker.png)

Switching from canonical to D2h natural orbitals and pushing to M = 5000–6000 (with direct QAT-rotated
integrals on 0.80–1.00 Å achieving `≤ 2.66e-15 Eh` tensor equivalence) moved all nine geometries to
**9.5–18.8 µEh below QAT HCI** and **64.7–281.0 µEh below QAT HI-VQE**, verified by the project
([`n2_m2_full_9geoms_CERT.md`](results/audits/n2_m2_full_9geoms_CERT.md)). All 9/9 WP0.1 oracle teachers
and all 9/9 56-qubit `Helios-2E` hybrid VGSQD + D2h-COO + mixed-estimator benchmarks (`0` real QPU) are
also verified by the project. [Programme page](research/n2/README.md) ·
[High-M report](research/n2/MILESTONE2_HIGH_M_REPORT.md) · [Helios-2E VGSQD](research/n2/MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md)

## 2Fe–2S

![2Fe-2S error against determinant count](research/2fe2s/figures/current/fe2s2_truth_curve.png)

Our project-verified deployable hybrid record combines Core-Optimized Orbitals (`coo_from_dmrg_no`, warm-started
from deployable DMRG M = 500 NOs) with real 40-qubit `Helios-2E` `QSystemErrorModel` shots and spin-complete
Arm A expansion to reach **`−116.60558238 Eh`** at **`10.0 M` determinants** (`+26.74 µEh` above exact FCI,
`<S²> = 2.39×10⁻¹⁷`, residual `9.82×10⁻⁹ Eh`; [`2fe2s_m4_part_b2_hybrid_singlet_CERT.md`](results/audits/2fe2s_m4_part_b2_hybrid_singlet_CERT.md)) —
beating our earlier Arm A singlet (`−116.6053717 Eh`, 7.85 M dets) by 0.211 mEh, QAT HCI by 0.157 mEh,
HI-VQE (`−116.604779 Eh`, 63.9 M dets) by 0.803 mEh, and IBM/RIKEN BS-SQD (`−116.603964 Eh`, 210 M dets) by
1.618 mEh. All four milestones (`M1–M4`, including live zero-ancilla phase-interference on `Helios-2E`, `0` real QPU)
passed the project checks. [Programme page](research/2fe2s/README.md) · [Milestone 4 report](research/2fe2s/MILESTONE4_SPIN_ADAPTED_QRE_REPORT.md)

## 4Fe–4S

![4Fe-4S energy landscape](research/4fe4s/figures/current/fe4s4_energy_landscape.png)

Localized orbitals were the missing ingredient: the same DMRG in the tracker's canonical
orbitals stays trapped 390–1,000 mEh higher. Our flagship balanced-fragment `12_34` SU(2) DMRG
at `M = 3000` (`-327.24004449 Eh`, `⟨S²⟩ = 2.96×10⁻¹⁴`) is **65.0 mEh below QAT TrimCI**,
**0.408 mEh below Li–Chan DMRG `D = 4,000`**, and **4.97 mEh below IBM/RIKEN BS-SQD**
(`-327.235076 Eh`). Our complete bipartite-cut 2-site Givens **EMO-DMRG ladder** (`4fe4s_emo_dmrg_CERT.json`,
`PASS`) further improves matched-`M` variational energy by **`-2.012 / -1.234 / -0.802 mEh`**
at `M = 250 / 500 / 1000 v2` (`-327.23419908 / -327.23412737 Eh`, `-3.735 mEh` vs `S1-EMO`).
On real **`Helios-1`**, our 72-qubit **`SPSCI` `12.0M` + full 6-state `20.0M` stretch**
(`4fe4s_spsci_12m_helios1_CERT.json`, `PASS`, Dec 24 job `baec4515`, `337.20 HQC`) reaches
`12M` `E = -327.23548354` / `E_P = -327.23869465 Eh` (`10/10` shuffles, `p = 1/11 = 0.0909`) and
**`20M` `E = -327.236211` / `E_P = -327.239355 Eh`** (`-1.135 mEh` vs IBM/RIKEN SQD,
`-2.495 mEh` vs PrOSCI `3M`, `+40.0 µEh` vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles; no QA claim),
while classical `20M` `all-strings` reaches **`E_P = -327.240420 Eh`** (`-0.375 mEh` below our
`M=3000` DMRG). Complete `20q–36q` spin+ligand dynamics (`4fe4s_dynamics_32q36q_CERT.json`, `PASS`)
completes `4/4` `TDVP v3 M=512` for both `32q` (`S_max = 5.298`) and `36q` (**`S_max = 5.533`**,
`|TDVP-TEBD| = 0.19982`, opposite `Fe4` sign).
[Programme page](research/4fe4s/README.md) · [QAT Packet](docs/submissions/4fe4s_qat_packet.md) · [Status](research/4fe4s/STATUS.md)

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

## Cite this repository

Please cite Monit Sharma and Hoong Chuin Lau when using the software, methods, or benchmark results for N₂, [2Fe–2S], or [4Fe–4S]. Include the commit you used so readers can recover the same version.

> Sharma, M., & Lau, H. C. (2026). *Quantum chemistry benchmark programmes* [Research software and benchmark results]. GitHub. [Repository](https://github.com/MonitSharma/quantum_chemistry)

The [project citation file](CITATION.cff) provides machine-readable metadata. For the nine-geometry N₂ dataset, use the [version-specific benchmark citation](https://github.com/MonitSharma/quantum_chemistry/blob/n2/README.md#cite-the-benchmark).

## Navigation

[Canonical status](results/project_state/CANONICAL_STATUS.json) · [Programme index](research/README.md) · [Reproducibility](REPRODUCIBILITY.md) · [Results index](docs/RESULTS_INDEX.md) · [Shared methods](methods/README.md) · [Scripts](scripts/README.md)

## Canonical headline index

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605609120429 | -116.605425000000 | -0.184120 | CERTIFIED |
| N2 3.00 A | -108.961509747293 | -108.961496200000 | -0.013547 | VALIDATED |
| 4Fe-4S | -327.240044494658 | -327.175000000000 | -65.044495 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The table is generated from the canonical ledger. VALIDATED means a retained state with a
matching independent replay; CERTIFIED adds the full-space residual evidence documented for
2Fe–2S. The classical reference is QAT HCI for N₂ and 2Fe–2S and QAT TrimCI for 4Fe–4S.
