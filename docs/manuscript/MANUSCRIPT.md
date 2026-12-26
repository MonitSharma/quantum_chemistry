# Ground States and Spin Dynamics of `[2Fe–2S]`, `N₂`, and `[4Fe–4S]`: Variational Benchmarks and Trapped-Ion Experiments

**Authors:** Monit Sharma & Hoong Chuin Lau (Singapore Management University, Singapore)  
**Date:** 26 December 2026 (All 8/8 Workstream Audits `PASS`)  
**Preprint PDF (13 pages):** [**`paper.pdf`**](paper.pdf) ([LaTeX source](paper.tex) · [BibTeX](references.bib)) · **Project Webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>  
**Repository:** `https://github.com/MonitSharma/quantum_chemistry` (`main`)  
**Companion Documents:** [Supplementary Information (`SUPPLEMENTARY_INFO.md`)](SUPPLEMENTARY_INFO.md) · [`[4Fe–4S]` QAT Submission Packet (`4fe4s_qat_packet.md`)](../submissions/4fe4s_qat_packet.md) · [Canonical State Ledger (`CANONICAL_STATUS.json`)](../../results/project_state/CANONICAL_STATUS.json)

---

## Abstract

We present an audited, provenance-complete study across all three canonical **Quantum Advantage Tracker (QAT)** electronic-structure benchmarks: **`[2Fe–2S]`** `CAS(30e, 20o)` (`40` qubits, exact FCI known), **`N₂`** `cc-pVDZ CAS(14e, 28o)` (`56` qubits, `9` bond lengths `0.80–3.00 Å`), and the **`[4Fe–4S]`** iron–sulfur cubane `CAS(54e, 36o)` (`72` qubits, `8.86 × 10¹⁵` determinants). Every headline variational state is backed by independent fresh-process Rayleigh replay (`≤ 10⁻¹² Eh`), exact spin diagnostics, and cryptographic SHA-256 provenance, while all quantum-hardware measurements stay permanently capped at **`30` real Quantinuum `Helios-1` jobs (`5,073.44 HQC`)** with zero additional hardware spend in our December 25 verification wave.

Our study establishes five primary results:
1. **Classical & Deployable Hybrid Benchmarks Across All Three QAT Systems:** On `[2Fe–2S]`, deployable `COO + Helios-2E + Arm A` (`10.0M` determinants, `4.16%` of FCI) reaches **`-116.60558238 Eh`** (`+26.74 µEh` above exact FCI `-116.60560912 Eh`, `⟨S²⟩ = 2.39 × 10⁻¹⁷`). On `N₂`, SU(2) DMRG (`M = 5000–6000`) beats QAT HCI by `-9.5` to `-18.8 µEh` across all `9/9` geometries, and our **deployable `D = 9.5M` (`max_open = 12`) hybrid singlet** crosses **strictly below QAT HI-VQE on all `4/4` primary anchors** (`1.10 Å: -42.36`, `1.50 Å: -46.71`, `2.00 Å: -30.65`, `3.00 Å: -115.27 µEh`; honest null `|X_Q| ≤ 0.008 µEh`). On `[4Fe–4S]`, balanced-fragment `12_34` SU(2) DMRG at `M = 3000` achieves **`-327.24004449 Eh`** (`⟨S²⟩ = 2.96 × 10⁻¹⁴`), beating published Li–Chan `D = 4000` by `-0.408 mEh`, QAT TrimCI by `-65.04 mEh`, and IBM/RIKEN BS-SQD by `-4.97 mEh`.
2. **True Bipartite-Cut 2-Site Givens EMO-DMRG (`0.0 HQC`):** Preserving Fe-center locality (`Fe = [5,5,5,5]`, `Fe_IPR = 0.9481`, `dimer_purity = 0.9966`) while minimizing bipartite MPS cut entanglement yields consistent variational improvements over fixed-orbital baselines across `M = 250` (`-2.012 mEh`), `M = 500` (`-1.234 mEh E_ray`, `RSS -4.94%`), and `M = 1000 v2` (`E_sw = -327.23419908 Eh`, `E_ray = -327.23412737 Eh`, replay `dE = 5.68 × 10⁻¹⁴ Eh`, `-0.802 / -0.704 / -0.631 mEh` vs flagship `sw5/sw6/1-site`, `-3.735 mEh` vs single-orbital `S1-EMO`).
3. **Real `Helios-1` 72-Qubit `[4Fe–4S]` Spin-Projected SCI (`12.0M` + Full 6-State `20.0M` Stretch):** Using `384/500` valid shots from archived Dec 24 `Helios-1` job `baec4515-c7f4-4959-838a-9391c104fcc6` (`337.20 HQC`, zero DMRG input), at **`12.0M`** we obtain primary unprojected `E = -327.23548354 Eh` (`-0.408 mEh` vs IBM/RIKEN) and companion `E_P = -327.23869465 Eh` (`-1.835 mEh` vs PrOSCI `3M`, beating **`10/10` shuffles**, `p = 1/11 = 0.0909`). Scaling matrix-free (`≤ 9.2 GiB` RSS, `6/6` states verified `|dE| ≤ 4.04 × 10⁻¹² Eh`, `0.0` new HQC) to **`20.0M`** widens every margin: **`Helios-1` `E = -327.236211 Eh`** (`-1.135 mEh` vs IBM/RIKEN `3×10¹⁰`-det SQD, `2.8×` wider than `12M`) and **`E_P = -327.239355 Eh`** (`-2.495 mEh` vs PrOSCI `3M`, **only `+40.0 µEh` above IBM/RIKEN `D = 4000` SU(2) DMRG**), beating `3/3` shuffles (`+0.640 / +0.602 mEh`) and `1-det` (`-1.093 / -1.089 mEh`). Classical `20.0M` **`all-strings`** reaches **`E_P = -327.240420 Eh`** (**`-0.375 mEh` below our `M = 3000` SU(2) DMRG**, `-1.025 mEh` below IBM/RIKEN `D = 4000` DMRG). **Zero quantum advantage claim:** classical `all-strings` remains strictly lower, and `3/3` `20M` shuffles (`4/10` at `12M`) beat IBM/RIKEN `E` while all beat PrOSCI `3M` `E_P`.
4. **Honest Attribution of Error Detection, Encoding Overhead, and Coherent Phase:** On `[4Fe–4S]`, `[[74,72,2]]` Iceberg emulation exhibits systematic X-check inversion (`P(X|gczn) = 13/52 = 25.0%`) that improves sharply upon disabling coherent dephasing (`14/50 → 16/20`, `P(X|gczn) 7/9 = 77.8%`; `n_gates = 0` confound explicitly disclosed), leaving bare 72q `SPSCI` (`0.878 HQC/usable`) strictly preferred (`1.625×` encoding HQC overhead). On stretched `N₂` (`R = 2.00 Å`, Dec 2 real `Helios-1`), combining `[[4,2,2]] × 2` stabilizers with free logical `N_L = 2` post-selection yields an exact equal-HQC crossover at **`B* = 196.40 HQC`**. A verified `7,702.0 HQC` `Helios-1SC` replay blueprint covers multi-`R` `[[4,2,2]] × 2`, Chao–Reichardt mid-circuit flag checks (`0.0 → 1.0` exact hook detection), Iceberg `[[8,6,2]]` `CAS(6e,6o)`, and a `56q` zero-ancilla `S+H` phase-interference witness (`2 Im = -0.782325`, `33.93σ` at `500` shots).
5. **Beyond-Workstation `[4Fe–4S]` `20q → 36q` Spin+Ligand Dynamics:** Extending our verified real `Helios-1` `20q` quench (`Dec 2` Fe3 intervention `Δ = 0.381 ± 0.082` vs `0.390` exact) to `32q–36q` (`601M–9.08B` Hilbert-space dimension), independent pure-NumPy/SciPy `U(1)`-MPS TEBD (`M = 512`) vs `pyblock2` `TDVP v2` (`M = 256`) diverges by **`958.5×` in MAE** and **`854.4×` in max `|Δ⟨S_z⟩|`** (`36q/20q` at `t = 4.0`). Full `4/4` **`TDVP v3 M = 512`** trajectories complete at `32q` (`t = 4.00 S_max = 5.298`, `drift = 0.12517`, `|TDVP-TEBD| = 0.04538`) and **`36q` (`t = 4.00 S_max = 5.533`, $e^S \approx 253$, `drift = 0.11910`, `|TDVP-TEBD| = 0.19982`, opposite `Fe4` sign `-0.0405` vs `+0.0234`)**. Matched bridging-sulfur pathway ablation gives robust `M = 512` contrasts of **`0.8773`** (`32q`, `504 RZZ`) and **`1.0164`** (`36q`, `648 RZZ`), supported by `39/39` official `Helios-1SC` quotes (`31,976.0 HQC`).

---

## 1. Introduction and Scientific Integrity Policy

Strong electronic correlation in transition-metal clusters and multiply-bonded molecules remains a flagship proving ground for quantum and hybrid algorithms. Yet published quantum-assisted chemistry claims frequently conflate distinct quantities: variational subspace upper bounds versus non-variational extrapolations, raw versus recovered hardware bitstrings, emulator runs versus real QPU executions, and heuristic determinant counts versus matched classical controls.

This work enforces four strict methodological invariants across every experiment and table:
1. **Strict Provenance Separation:** Real Quantinuum **`Helios-1`** hardware spend is permanently capped and audited at **`30` completed jobs = `5,073.44 HQC`** (`results/audits/zero_new_helios1_audit.json`, `PASS`). `Helios-1E` noisy emulation, `Helios-2E` emulation, `SelenePlus` (`0.0 HQC`, `real_hardware=false`, `is_helios1e=false`), `Helios-1SC` syntax/pricing quotes (`0.0 HQC`), and local calibrated Monte Carlo forecasts are never commingled with real hardware results.
2. **Primary Variational Bounds vs. Companion Estimators:** Unprojected Rayleigh energies `E = ⟨Ψ|H|Ψ⟩` (QAT primary) and spin-projected quotients `E_P = ⟨Ψ|H P₀|Ψ⟩ / ⟨Ψ|P₀|Ψ⟩` (companion) are always reported separately with exact independent verification (`≤ 10⁻⁸ Eh`). Non-variational extrapolations and PT2 estimates are excluded from variational leaderboards.
3. **Matched Classical & Statistical Null Controls:** Every sampled determinant pool is tested against orbital-frequency-preserving shuffles, `1-det` baselines, zero-sample `all-strings` classical selection, and SU(2) DMRG. When classical controls match or beat a quantum seed (e.g., `N₂ D = 9.5M` `|X_Q| ≤ 0.008 µEh`, `[4Fe–4S]` `12M` vs `all-strings`), the null or negative attribution is stated plainly.
4. **Reproducible Cryptographic Verification:** Every retained wavefunction, FCIDUMP, shot archive (with chunk-boundary duplicate stripping audited verbatim), and audit certificate is pinned by SHA-256 hash.

![Three-System QAT Electronic-Structure Benchmark Portfolio](../../research/figures/fig1_portfolio_overview.png)
*Figure 1. Overview of certified variational results across `[2Fe–2S]` (40q), `N₂` (56q), and `[4Fe–4S]` (72q). Generated reproducibly by `scripts/plotting/generate_publication_figures.py`.*

---

## 2. Three-System Portfolio Summary

| System | Active Space / Qubits | Best Classical / Hybrid Variational (This Work) | External Reference | Key Margin / Finding | Real `Helios-1` Jobs / HQC | Audit Certificate |
|---|---|---:|---:|---|---:|---|
| **`[2Fe–2S]`** | `CAS(30e, 20o)` / `40q` | FCI `-116.60560912 Eh`; Hybrid `10M` **`-116.60558238 Eh`** | HI-VQE `-116.604779` (`63.9M`); HCI `-116.605425` | `10M` hybrid `+26.74 µEh` vs FCI, `⟨S²⟩ = 2.39×10⁻¹⁷`, `-0.803 mEh` vs HI-VQE; Track A2 `5.68σ` phase interference | `1` / `317.90` | `2fe2s_m4_part_b2_hybrid_singlet_CERT.json`, `track_a_real_helios1_CERT.json` |
| **`N₂`** (`9` geoms) | `CAS(14e, 28o)` / `56q` | SU(2) DMRG `M=5000–6000`; **`D=9.5M` hybrid** (`max_open=12`) | QAT HCI & HI-VQE (`0.80–3.00 Å`) | DMRG **`-9.5` to `-18.8 µEh`** vs HCI; `D=9.5M` **`-30.65` to `-115.27 µEh`** vs HI-VQE (4/4 anchors, `\|X_Q\| ≤ 0.008 µEh`) | `21` / `3,301.76` | `n2_m2_full_9geoms_CERT.json`, `n2_high_d_hybrid_CERT.json`, `n2_early_ftqc_helios1e_CERT.json` |
| **`[4Fe–4S]`** | `CAS(54e, 36o)` / `72q` | `12_34` DMRG `M=3000` **`-327.24004449 Eh`**; `20M all-strings` **`E_P=-327.240420 Eh`**; `Helios-1 20M` **`-327.236211 / -327.239355 Eh`** | TrimCI `-327.175`; Li–Chan `-327.239637`; BS-SQD `-327.235076`; PrOSCI `-327.23686` | `Helios-1 20M` `-1.135 mEh` vs BS-SQD, `-2.495 mEh` vs PrOSCI `3M`, `+40.0 µEh` vs IBM/RIKEN `D=4000` DMRG (`3/3` shuffles; `12M`: `10/10`, `p=1/11`) | `8` / `1,453.78` | `4fe4s_m3c_flagship_12_34_m3000_CERT.json`, `4fe4s_emo_dmrg_CERT.json`, `4fe4s_spsci_12m_helios1_CERT.json`, `4fe4s_dynamics_32q36q_CERT.json` |
| **Total Real `Helios-1`** | — | — | — | **Permanent cap verified (`0` new real HQC)** | **`30` / `5,073.44`** | `zero_new_helios1_audit.json` (`PASS`) |

---

## 3. `[4Fe–4S]` 72-Qubit Spin-Projected SCI, Error Detection, and Bipartite Givens EMO-DMRG

### 3.1 Real `Helios-1` 72q `SPSCI` at `12.0M` and Matrix-Free `20.0M` Determinants

Archived Dec 24 `Helios-1` job `baec4515-c7f4-4959-838a-9391c104fcc6` (`337.20 HQC`, `72` qubits, `188` 2Q gates, `depth_2q = 22`) produced `500` deduplicated shots (`1` chunk-boundary shot-0 duplicate removed) with **`384` valid `(27α, 27β)` shots (`76.8%`, `0.878 HQC/usable shot`)**. Expanded to **`12.0M` and `20.0M` determinants** with zero DMRG input and verified by independent full projection (`|dE| ≤ 5.17 × 10⁻¹⁰ Eh` at `12M`; `|dE| ≤ 4.04 × 10⁻¹² Eh` at `20M`):

- **`12.0M` Headline & Null Controls:** `Helios-1` gives `E = -327.2354835393 Eh`, `E_P = -327.2386946547 Eh` (`w = 0.127938`, `⟨S²⟩ = 6.8784`), beating **`10/10`** matched shuffles (exact rank `p = 1/11 = 0.0909`; `E` gap `+0.496 mEh`, `t = 9.30`; `E_P` gap `+0.485 mEh`, `t = 10.06`). `1-det` gives `-327.234467 / -327.237671 Eh`; classical `all-strings` gives `-327.236415 / -327.239622 Eh`.
- **`20.0M` Matrix-Free Scaling Stretch (`6/6` states, `≤ 9.2 GiB` RSS, `0.0` new HQC):**
  - **`g20M_helios1` (`4aee51b2ab14…`):** `E = -327.23621108 Eh` (`-1.135 mEh` vs IBM/RIKEN SQD, `2.8×` wider than `12M`), `E_P = -327.23935495 Eh` (`-2.495 mEh` vs PrOSCI `3M`, **only `+40.0 µEh` above IBM/RIKEN `D = 4000` SU(2) DMRG**, `w = 0.132049`, `⟨S²⟩ = 6.6299`), beating `3/3` shuffles (`+0.640 / +0.602 mEh`) and `1-det` (`-1.093 / -1.089 mEh`).
  - **`g20M_full` (classical `all-strings`, `1fdfd366e103…`):** `E = -327.23728983 Eh`, **`E_P = -327.24041979 Eh`** (**`-0.375 mEh` below our `M = 3000` SU(2) DMRG**, `-1.025 mEh` below IBM/RIKEN `D = 4000` DMRG).
- **Honest Interpretation:** Every margin widens smoothly from `12M → 20M`, yet **`4/10` (`12M`) and `3/3` (`20M`) shuffles beat IBM/RIKEN `E` and all beat PrOSCI `3M` `E_P`**, and classical `all-strings` remains strictly lower at both sizes (`+1.079 / +1.065 mEh` gap at `20M`). Thus, **zero quantum advantage** is claimed.

### 3.2 `[[74,72,2]]` Iceberg X-Check Diagnosis & Dec 16 `370`-Det Control

In `Helios-1E` emulation (`QSystemErrorModel`), the `[[74,72,2]]` error-detected circuit suffers systematic X-check inversion (`P(X|gczn) = 13/52 = 25.0%`, binomial `p = 0.00041` vs `50%`). Disabling coherent dephasing (`smoke_no_coh`, `16.184 HQC`, `coherent_dephasing=False`, **`n_gates = 0` confound explicitly disclosed**) raises X pass from `14/50 (28%) → 16/20 (80%)` and `P(X|gczn)` from `25.0% → 7/9 (77.8%)`. Follow-up `SelenePlus` (`0.0 HQC`) smoke receipts confirm pipeline parity. Because the encoded circuit carries a `1.625×` HQC overhead relative to bare 72q `SPSCI` (`76.8%` valid rate), bare `SPSCI` remains strictly more cost-efficient per usable shot. Separately, our Dec 16 `370`-determinant Hamiltonian control (`cubane_370_control_CERT.json`, `PASS_WITH_MINOR_NOTES`, README reference-singlet gap typo corrected from `465.67` to `465.71 mEh`) confirmed that Hamiltonian-only selection (`B_K64`: `-327.011444 Eh`) lowers energy `2.53×` as much as the raw `370` measured determinants (`-326.868104 Eh`) at equal determinant count.

### 3.3 True SU(2) Bipartite-Cut 2-Site Givens EMO-DMRG (`0.0 HQC`)

Whereas naive single-orbital entropy minimization (`S1-EMO`) delocalizes Fe $3d$ orbitals and increases bipartite entanglement, our **bipartite-cut 2-site Givens SU(2) EMO-DMRG** enforces exact orthogonal invariance (`||U^T U - I||_∞ ≤ 4.44 × 10⁻¹⁵`, `|d||g2||_F| ≤ 3.55 × 10⁻¹⁵`, cut-window spot check `|dE| = 4.26 × 10⁻¹⁴ Eh`) while preserving iron-center localization (`total_fe_weight_per_center = [5.0, 5.0, 5.0, 5.0]`, `Fe_IPR = 0.9481`, `dimer_purity = 0.9966`). Across the complete audited ladder (`4fe4s_emo_dmrg_CERT.json`, `PASS`, `⟨S²⟩ = 0.0`):
- **`M = 250` matched branch:** `bipartite_local m1` reaches `-327.21891060 Eh` (**`-2.012 mEh`** vs `fixed m1`, `S_red_max -0.0749`).
- **`M = 500` matched ladder (`250:4, 500:6`):** `bipartite_local` reaches `E_ray = -327.22762915 Eh` (**`-1.234 mEh`** vs `fixed_12_34`, `E_sw -1.225 mEh`, `peak RSS -4.94%`, replay `dE = 5.68 × 10⁻¹⁴ Eh`).
- **`M = 1000 v2` final run (`5/5` sweeps):** **`E_sw = -327.2341990761 Eh`**, **`E_ray = -327.2341273725 Eh`** (fresh replay `dE = 5.68 × 10⁻¹⁴ Eh`), **`-0.802 / -0.704 / -0.631 mEh`** below flagship `12_34` (`sw5 / sw6 / 1-site`), **`-3.735 mEh`** below historical `S1-EMO`, with `dw -5.6%` and `wall -18.9%`. Trade-offs (integral fill-in `1.325×`, transient `peak RSS = 53.02 GiB`, and smooth tapering `-2.01 → -1.23 → -0.80 mEh`) are transparently disclosed.

![4Fe-4S 72q SPSCI, [[74,72,2]] X-Check Diagnosis & Bipartite Givens EMO-DMRG](../../research/figures/fig2_fe4s4_72q_spsci.png)
*Figure 2. (a) Real `Helios-1` 72q `SPSCI` at `12.0M` (`10/10` shuffles, `p = 1/11`) and matrix-free `20.0M` (`3/3` shuffles; `g20M_full` classical `E_P = -327.240420 Eh` below `M = 3000` DMRG) versus `1-det`, `all-strings`, IBM/RIKEN SQD, PrOSCI `3M`, and SU(2) DMRG `M = 3000`. (b) `[[74,72,2]]` Iceberg X-check coherent-dephasing diagnosis (emulator only; `n_gates = 0` confound disclosed). (c) Complete bipartite-cut 2-site Givens SU(2) EMO-DMRG ladder (`0.0 HQC`).*

---

## 4. `[4Fe–4S]` `20q → 36q` Spin+Ligand Dynamics: Classical Entanglement Wall

Static ground-state chemistry obeys an area-like entanglement structure amenable to SU(2) DMRG. In contrast, real-time quench dynamics under ab-initio Fe $3d$ + bridging $\mu_3$-S couplings extracted directly from `p2b_circuit_params.npz` drives rapid volume-law entanglement growth. Building on our real `Helios-1` `20q` quench (`MAE = 0.027–0.050` out to `288 RZZ`) and Dec 2 equal-gate Fe3 intervention (`Δ = 0.381 ± 0.082` vs `0.390` exact), we audited two independent MPS time-evolution solvers across `20q–36q` (`601M–9.08B` Hilbert-space dimension; `4fe4s_dynamics_32q36q_CERT.json`, `PASS`):

- **Exact Small-System Anchors:** Two-time identities hold to `1.15 × 10⁻¹⁴` (`20q`) and `9.28 × 10⁻¹⁴` (`24q`). `TDVP v3` `32q M = 512` agrees with independent `U(1)`-MPS `TEBD M = 512` to `max_diff = 0.00223` at `t = 1.6` (`S_cut_max = 4.108`).
- **Classical Solver Divergence Wall (`t = 4.0`):** Between `20q` and `36q`, divergence between independent pure-NumPy/SciPy `U(1)`-MPS `TEBD` (`M = 256/512`) and `pyblock2` `TDVP v2` (`M = 256`) explodes by **`958.5×` in MAE** and **`854.4×` in max `|Δ⟨S_z⟩|`** (including an `Fe4` sign flip at `36q`). Completing full `4/4` **`TDVP v3 M = 512`** trajectories confirms this wall persists at `M = 512`: `32q` reaches **`S_max = 5.298`** (`drift = 0.12517`, `|TDVP-TEBD| = 0.04538`), while **`36q`** reaches **`S_max = 5.533`** ($e^S \approx 253$, `drift = 0.11910`, **`|TDVP-TEBD| = 0.19982`**, `MAE = 0.08424`, opposite `Fe4` sign **`-0.0405` vs `+0.0234`**). Superseded v1 TDVP is archived at `results/track_b_spin_dynamics/archive/spin_ligand_tdvp_results_v1_SUPERSEDED.json`.
- **Matched Bridging-Sulfur Pathway Ablation (`t = 2.5`, `M = 512`):** Removing the 4 strongest bridging sulfur orbitals versus 4 weakest controls at matched 2-qubit gate count gives converged contrasts of **`0.8773`** (`32q`, `504 RZZ`, `M256 → M512` drift `0.00105`) and **`1.0164`** (`36q`, `648 RZZ`).
- **Hardware Readiness (Zero New Real HQC):** `39/39` official `Helios-1SC` quotes total `31,976.0 HQC` (trajectory subset `11,341.0 HQC`, `32q/36q` ablation subset `9,495.0 HQC`), alongside completed `SelenePlus` (`0.0 HQC`, `tb_20q_t0p8_s1`, `S_z=0` survival `96.4%`) calibration and a local calibrated noise forecast (`32q/36q` `500`-shot `z = 14.39σ / 16.11σ`, strictly labeled local forecast, NOT real hardware).

![4Fe-4S 20q -> 36q Spin+Ligand Dynamics: Classical Wall & Bridging-S Ablation](../../research/figures/fig3_fe4s4_dynamics_20q36q.png)
*Figure 3. (a) Exact `20q` Krylov spin-quench trajectory with real `Helios-1` Track B hardware points and Dec 2 intervention annotation. (b) Divergence between independent `U(1)`-MPS TEBD and `pyblock2` `TDVP v2/v3` at `t = 4.0` (`958.5× MAE` jump `20q → 36q` at `M = 256`; persistent `M = 512` gap `0.19982` at `36q` with `TDVP v3 S_max = 5.533`). (c) Matched bridging-sulfur ablation contrast at `M = 512` (`t = 2.5`) with local calibrated `500`-shot SE bars.*

---

## 5. `N₂` Deployable `D = 9.5M` Hybrid Singlets & Early-FTQC Track C Blueprint

### 5.1 Crossing Strictly Below QAT HI-VQE on All 4/4 Primary Anchors (`0.0 HQC`)

Scaling our grid-free spin-complete `D₂h-A_g` sparse-CSR hybrid workflow (`vgsqd_pooled_qre` and matched `classical_control`) from `v2` (`D = 2.5M, 6.0M, 8.0M`, `max_open = 8`) to **`v3` (`D = 9.5M`, `max_open = 12`)** with chained SHA-256 warm starts (`n2_high_d_hybrid_CERT.json`, `PASS`) passes all gates (`max |⟨S²⟩| = 1.46 × 10⁻¹⁶`, `max residual = 1.71 × 10⁻⁸ Eh`, `RSS ≤ 39.24 GiB`) and places **both arms strictly below QAT HI-VQE on all `4/4` primary anchors (`8/8` solves)**:

| Geometry | `vgsqd_pooled_qre` (`Eh`) | `classical_control` (`Eh`) | `Δ` vs QAT HI-VQE (`µEh`) | `Δ` vs QAT HCI (`µEh`) | `v2 → v3` Drop (`µEh`) | `X_Q` (`µEh`) | `n_open = 10 / 12` Added |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `1.10 Å` | `-109.28108746` | `-109.28108747` | **`-42.36`** | `+34.74` | `-50.3` | `-0.003` | `671,328 / 6,468` |
| `1.50 Å` | `-109.12846691` | `-109.12846691` | **`-46.71`** | `+80.09` | `-104.8` | `+0.001` | `731,808 / 12,012` |
| `2.00 Å` | `-108.98501105` | `-108.98501105` | **`-30.65`** | `+177.65` | `-254.0` | `+0.001` | `1,024,632 / 15,708` |
| `3.00 Å` | `-108.96134397` | `-108.96134398` | **`-115.27`** | `+152.23` | `-338.3` | `-0.008` | `1,407,924 / 35,112` |

Because `|X_Q| ≤ 0.008 µEh` everywhere at `D = 9.5M`, we transparently record a **null asymptotic quantum-seed attribution**: expanding `max_open` from `8 → 12` drives the decisive energy drop (`-50.3` to `-338.3 µEh`), converging both seeds to identical spin-complete variational manifolds.

### 5.2 Early-FTQC Track C Blueprint (`37/37` `Helios-1SC` Quotes = `7,702.0 HQC`)

On our Dec 2 real `Helios-1` stretched-`N₂` archive (`R = 2.00 Å`, `m = 3`), adding free logical `N_L = 2` post-selection to `[[4,2,2]] × 2` stabilizers reduces error to `+6.56 ± 3.21 mEh` (`RMSE 7.69 mEh` at `638.04 HQC`) and yields an exact equal-HQC crossover **`B* = 15.0 + (V_enc - V_phys)/(b_phys² - b_enc²) = 196.40 HQC`** (`0.00 HQC` algebraic residual). Our audited Track C replay blueprint (`n2_early_ftqc_helios1e_CERT.json`, `PASS`) prepares four ready-to-execute suites (`37/37` `Helios-1SC` quotes = `7,702.0 HQC`, `0.0 HQC` spent):
- Multi-`R` `[[4,2,2]] × 2` (`1.50 / 2.00 / 3.00 Å`; `12` quotes / `1,688.0 HQC`) + `2` completed `SelenePlus` (`0.0 HQC`) receipts (`bl_1-50_phys4q_Z`, `bl_1-50_enc422x2_Z`).
- Chao–Reichardt mid-circuit flagged stabilizer checks (`QIRProfile.BASE`, exact hook-error detection jumps **`0.0 → 1.0`**; `18` quotes / `4,713.0 HQC`).
- Iceberg `[[8,6,2]]` `CAS(6e, 6o)` (`1.866×` HQC/shot ratio; `6` quotes / `954.0 HQC`).
- `56q` zero-ancilla `S+H` coherent phase-interference witness (`2 Im = -0.782325`, `SNR@500 = 33.93σ`; `1` quote / `347.0 HQC`).

![N2 Deployable High-D Hybrid (D=9.5M) & Early-FTQC Track C Blueprint](../../research/figures/fig4_n2_hybrid_and_early_ftqc.png)
*Figure 4. (a) `N₂` deployable spin-complete hybrid energy (`v2 → v3`, `max_open = 8 → 12`) crossing strictly below QAT HI-VQE on all `4/4` primary anchors (`|X_Q| ≤ 0.008 µEh`). (b) Analytical equal-HQC RMSE crossover anchored to Dec 2 real `Helios-1` data (`B* = 196.4 HQC`). (c) Audited `37`-quote `Helios-1SC` Track C replay blueprint (`7,702.0 HQC`, `0` spent).*

---

## 6. Discussion and Outlook

Our complete cross-system evidence clarifies exactly where classical tensor-network / compact-orbital solvers dominate and where near-term all-to-all trapped-ion processors offer scientifically defensible tests. For **static ground-state energy optimization**, classical SU(2) DMRG with localized/EMO orbitals and spin-complete selected CI dominate all three QAT benchmarks; spending further QPU budget on raw bitstring-sampling energy optimization is not justified. Conversely, three regimes show clear scientific signal: **(i)** high-survival 72-qubit state preparation and spin-projected SCI null-controlled experiments (`10/10` shuffles, `p = 1/11`), **(ii)** zero-ancilla phase-sensitive interference witnesses (`5.68σ` realized at `40q`; `33.93σ` designed at `56q`), and **(iii)** real-time spin+ligand quench dynamics at `32q–36q`, where independent classical MPS solvers diverge by nearly three orders of magnitude relative to `20q` (`958.5× MAE`).

---

## 7. Data and Code Availability

All numerical values, SHA-256 digests, audit certificates (`results/audits/*.{json,md}`), QAT submission packet (`docs/submissions/4fe4s_qat_packet.{md,json}`), and reproducible figure scripts (`scripts/plotting/generate_publication_figures.py`) are versioned in `https://github.com/MonitSharma/quantum_chemistry`, with a project overview at `https://monitsharma.github.io/portfolio/work/quantum-chemistry/`. Project-state integrity is verified deterministically by `scripts/certification/validate_project_state.py`.

## Acknowledgments

This project is supported by the National Research Foundation, Singapore through the National Quantum Office, hosted in A*STAR, under its Advanced Quantum Computing Infrastructure Funding Initiative (S25Q8D9001). Classical calculations were performed on the shared high-memory compute server at Singapore Management University, and physical quantum circuits were executed on Quantinuum's `Helios-1` platform via Quantinuum Nexus.
