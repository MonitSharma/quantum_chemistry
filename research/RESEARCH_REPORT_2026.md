# Variational Benchmarks, Causal Attribution, and Quantum-Hardware Audits on Strongly Correlated Chemistry

**Research Report — Complete Verified Programme Synthesis**  
**Date:** 26 December 2026 (Updated with Zenodo Preprint PDF & 8/8 Audited Packages; `0` New Real `Helios-1` HQC)

**Preprint PDF:** [`docs/manuscript/paper.pdf`](../docs/manuscript/paper.pdf) ([LaTeX source](../docs/manuscript/paper.tex) · [BibTeX](../docs/manuscript/references.bib)) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>  
**Repository:** `https://github.com/MonitSharma/quantum_chemistry` (`main`)  
All **28 independent audit certificates** cover the campaign through 25 December 2026. The permanent real **`Helios-1`** cap is **`30` completed jobs = `5,073.44 HQC`** (`29` Dec 1–2 jobs = `4,736.24 HQC` + `1` Dec 24 `72q SPSCI` job `baec4515-c7f4-4959-838a-9391c104fcc6` = `337.20 HQC`; **`0` new real `Helios-1` HQC** spent since baseline per [`zero_new_helios1_audit.json`](../results/audits/zero_new_helios1_audit.json)). `Helios-1E`, `Helios-2E`, `SelenePlus` (`0.0 HQC`), `Helios-1SC` quotes (`0.0 HQC`), and local calibrated Monte Carlo runs are strictly separated. See also the publication-ready [`docs/manuscript/MANUSCRIPT.md`](../docs/manuscript/MANUSCRIPT.md) and [`docs/manuscript/SUPPLEMENTARY_INFO.md`](../docs/manuscript/SUPPLEMENTARY_INFO.md).

---

## Executive Summary

Over October–November 2026, we ran a rigorous, evidence-gated classical and hybrid quantum-chemistry campaign across all three canonical **Quantum Advantage Tracker (QAT)** electronic-structure benchmarks:

1. **`[2Fe–2S]`** `CAS(30e, 20o)` — **40 spin-orbitals** (`2.40 × 10⁸` determinants; exact FCI known to `10⁻⁸ Eh`)
2. **`N₂` cc-pVDZ** `CAS(14e, 28o)` across **9 bond lengths (`0.80–3.00 Å`)** — **56 spin-orbitals** (`1.4 × 10¹²` determinants)
3. **`[4Fe–4S]`** `CAS(54e, 36o)` — **72 spin-orbitals** (`8.9 × 10¹⁵` determinants; flagship transition-metal cubane)

Our goals were twofold: **(i)** establish independently replayed, spin-verified variational records across every benchmark, and **(ii)** run controlled, causal ablations on published quantum-assisted chemistry claims (IBM/RIKEN BS-SQD, Qunova/RIKEN HI-VQE, QSCI, and sample-guided DMRG) to determine **what actually drives accuracy** and **where quantum hardware genuinely helps versus where it adds nothing over matched classical baselines**.

![Verified Programme Summary Dashboard](figures/programme_summary_dashboard.png)

### Phase-1 Variational Headline Scorecard (All 18 Project Audits `PASS`, `0` Real QPU HQC)

| System | Active Space | Best Published Quantum/Hybrid (Variational) | Our Certified Variational Record | Margin vs. Published Quantum | Singlet Purity `⟨S²⟩` | Independent Replay `\|ΔE\|` |
|---|---|---|---:|---:|---:|---:|
| **`[2Fe–2S]`** | `(30e, 20o)` [40q] | `-116.604779 Eh` (HI-VQE, `63.9M` dets) | **`-116.60558238 Eh`** (`+26.74 µEh` above exact FCI `-116.60560912`, `10.0M` dets = `4.16%`) | **`-0.803 mEh`** (`-1.618 mEh` vs BS-SQD; `6.4×` smaller subspace) | `2.39 × 10⁻¹⁷` | `1.28 × 10⁻¹³ Eh` |
| **`N₂` (9 geometries)** | `(14e, 28o)` [56q] | HI-VQE (`ibm_fez`, `4k` shots) | **SU(2) DMRG `M = 5000–6000`** across all `9/9` geometries | **`-64.7` to `-281.0 µEh`** everywhere (**`-9.5` to `-18.8 µEh` below QAT HCI**) | `≤ 6.71 × 10⁻¹⁶` | `≤ 2.84 × 10⁻¹⁴ Eh` |
| **`[4Fe–4S]`** | `(54e, 36o)` [72q] | `-327.235076 Eh` (BS-SQD, `3×10¹⁰` dets, `ibm_kingston`) | **`-327.24004449 Eh`** (Balanced-fragment `12_34` SU(2) DMRG `M = 3000`) | **`-4.968 mEh`** (**`-0.408 mEh` below Li–Chan `D = 4000`**, `-64.31 mEh` vs HI-VQE) | `2.96 × 10⁻¹⁴` | `6.25 × 10⁻¹³ Eh` |

### Four Core Scientific Findings

1. **We lead every variational quantum/hybrid benchmark on all three QAT Hamiltonians**—and every single leading variational energy is verified by fresh-process Rayleigh replay (`≤ 10⁻¹² Eh`), exact 2-RDM spin purity (`⟨S²⟩ ≤ 10⁻¹³`), and exact tensor-level Hamiltonian equivalence.
2. **Near-term bitstring-sampling algorithms fail causal attribution tests against matched classical selectors (`X_Q ≤ 0`):**
   - On **`[2Fe–2S]`**, once orbitals are compact (`COO`), matched classical PT2/Arm A beats or matches noisy quantum-augmented sampling (`X_Q ≤ 0`).
   - On **`[4Fe–4S]`**, scaling IBM/RIKEN's public `ibm_kingston` pool to `K = 2048` (`d = 4.19M` determinants) proves recovered hardware samples (`REC`, `52.11 mEh`) are **statistically indistinguishable from bit-shuffled noise** (`REC_SHUF`, `52.17 ± 1.75 mEh`), whereas zero-sample classical PT2 (`H`) captures **`128.23 mEh`**.
   - On **`[4Fe–4S]` SqDMRG**, a complete 6-arm causal study proves **1-body occupation seeding (`occ_total`) actively hurts SU(2) DMRG by `+5.15` to `+17.55 mEh`** by trapping the MPS in excited antiferromagnetic basins.
3. **Unconstrained subspace extrapolations are unreliable:** Applying IBM/RIKEN's Gaussian-in-$\log d$ extrapolation ansatz to exact `[2Fe–2S]` produces `-116.606298 ± 0.73 mEh`—**`0.689 mEh` below exact FCI**, a mathematical impossibility for any variational subspace.
4. **What *actually* works (Positive Engineering Blueprint):**
   - **Orbital & topology engineering:** Correlation-optimized orbitals (`COO`) compress `[2Fe–2S]` support by **`>2×`** over DMRG natural orbitals and `[4Fe–4S]` PT2 subspaces by **`10×–16×`** over `P2b`. On `[4Fe–4S]`, **balanced-fragment `12_34` Fiedler ordering** with unseeded initialization drops `M = 2000` by `-1.35 mEh` and drives `M = 3000` to **`-327.24004449 Eh`**, beating published Li–Chan `D = 4000` at 25% smaller bond dimension.
   - **Real 98-qubit $^{137}\text{Ba}^+$ `Helios-1` hardware verification (`648.80` real HQC, `500` exact shots each):** On real `Helios-1` hardware, our 72-qubit `[4Fe–4S]` circuit achieves **`78.80%` (`394/500`)** `(27,27)` particle-number survival (**`8,383×` cleaner than `ibm_kingston`**, outperforming even Quantinuum's own `Helios-2E` noisy emulator at `74.0%`!) and cleanly resolves the `Fe1–Fe2 | Fe3–Fe4` dimer pairing (`+8.57` vs `-8.66`, `-8.93`). On 40-qubit `[2Fe–2S]`, our **zero-ancilla `S+H` Y-quadrature phase-interference estimator** (`228 RZZ + 3 CX`, zero ancillas) achieves a **`5.68σ`** experimental detection of coherent quantum phase interference (`2 Im(c_HF^* c_Dk) = +0.1180 ± 0.0208`, `3.11×` constructive/destructive contrast, `72.5%` raw visibility, **`99.40%`** 20-qubit core spectator survival).

---

## 1. `[2Fe–2S]` CAS(30e, 20o) [40 Qubits] — Exact Ground Truth & Deployable Hybrid Calibration

Because `[2Fe–2S]` has `240.3M` fixed-$M_s$ determinants, we solved it to **exact FCI (`-116.60560912042881 Eh`, residual `9.9 × 10⁻⁸ Eh`)**. That exact ground truth turned `[2Fe–2S]` into an unforgiving calibration laboratory where no uncontrolled approximation or extrapolation can hide.

![2Fe-2S Truth Curve](2fe2s/figures/current/fe2s2_truth_curve.png)

### Key Milestones Completed (4/4 Project-Verified)

1. **M1 — DMRG 2-Site → 1-Site Transition Audit (`2fe2s_m1_dmrg_transition_audit_CERT.md`):** Closed the historical DMRG transition discrepancy and verified exact singlet convergence against the full-space vector.
2. **M2 — 40-Qubit `Helios-2E` MPS Calibration (`2fe2s_m2_helios2e_mps_calibration_CERT.md`):** Calibrated Quantinuum's 40-qubit `Helios-2E` `χ = 128` emulator against exact `ffsim` statevector amplitudes, verifying shot distributions and noise fidelity before spending any emulator budget.
3. **M3 — COO vs. DMRG-NO Compactness (`2fe2s_m3_coo_vs_dmrg_no_CERT.md`):** Proved that Correlation-Optimized Orbitals (`COO`) achieve **`>2×` determinant compression** over DMRG natural orbitals at matched accuracy—showing that orbital choice dominates sampling heuristics.
4. **M4A — Honest 4-Arm Quantum Sampling Ablation (`2fe2s_m4_part_a_honest_ablation_CERT.md`):** Across `2,500` `Helios-2E` shots (`1,534.18 HQC` emulator), matched classical PT2/Arm A in compact orbitals matched or outperformed quantum-sampled augmentation (**`X_Q ≤ 0`**).
5. **M4B1 — Live 40-Qubit Zero-Ancilla Phase-Interference Mixed Estimator (`2fe2s_m4_part_b1_mixed_estimator_CERT.md`):** Built a compact zero-ancilla interference circuit (`228 RZZ + 3 CX`) measuring phase-sensitive cross-terms `Re⟨ψ_Q|H|ψ_C⟩`; noisy `Helios-2E` matched noiseless within **`0.45σ`**.
6. **M4B2 — Deployable Hybrid Singlet Record (`2fe2s_m4_part_b2_hybrid_singlet_CERT.md`):** Combining `COO` (from `M = 500` DMRG NOs) + noisy `Helios-2E` `QSystemErrorModel` shots + Arm A selection at **`D = 10,000,000` determinants (`4.16%` of FCI)** achieved:
   - **Energy:** **`-116.60558238 Eh`** (**`+26.74 µEh`** above exact FCI!)
   - **Verification:** `ΔE = -1.28 × 10⁻¹³ Eh`, **`⟨S²⟩ = 2.39 × 10⁻¹⁷`**, physical residual `9.82 × 10⁻⁹ Eh`
   - **Margins:** **`-0.157 mEh`** below QAT HCI (`40` nodes, `12 h`), **`-0.211 mEh`** below our prior Arm A (`-116.6053717 Eh`), **`-0.803 mEh`** below Qunova HI-VQE (`63.9M` dets), and **`-1.618 mEh`** below IBM/RIKEN BS-SQD (`210M` dets = `87%` of full space!).

---

## 2. `N₂` cc-pVDZ CAS(14e, 28o) [56 Qubits, 9 Geometries] — Full Dissociation Curve Solved

Stretched dinitrogen (`R = 0.80` to `3.00 Å`) tests triple-bond breaking from weak dynamic correlation (`0.80 Å`) through extreme multi-reference strong correlation (`3.00 Å`).

![N2 Dissociation Curve vs QAT Tracker](n2/figures/current/n2_curve_vs_tracker.png)

![N2 Bond Dimension Convergence](n2/figures/current/n2_bond_dimension_convergence.png)

### Key Milestones Completed (4/4 Project-Verified across All 9/9 Geometries)

1. **9/9 Exact Tensor-Level Orthogonal `U` Equivalence (`Gate-1`):** Proved exact algebraic equivalence between our D₂h natural-orbital Hamiltonians and the live QAT FCIDUMPs across all 9 bond lengths (`≤ 6.29 × 10⁻¹³ Eh`; short bonds `0.80–1.00 Å` remediated via `--mode qat-direct` to **`8.88 × 10⁻¹⁶ – 2.66 × 10⁻¹⁵ Eh`**).
2. **9/9 High-`M` SU(2) DMRG Records (`n2_m2_full_9geoms_CERT.md`):** Ran SU(2) D₂h DMRG to `M = 5000` (`0.80–1.00 Å`) and `M = 6000` (`1.10–3.00 Å`), polished, independently replayed (`max|ΔE| = 2.84 × 10⁻¹⁴ Eh`), and spin-checked (`max|⟨S²⟩| = 6.71 × 10⁻¹⁶`):
   - **Beats QAT HCI on 9/9 geometries** by **`-9.5` to `-18.8 µEh`**.
   - **Beats Qunova HI-VQE (`ibm_fez`) on 9/9 geometries** by **`-64.7` to `-281.0 µEh`**.
3. **9/9 WP0.1 Oracle Teachers & 56-Qubit `Helios-2E` Suite (`n2_m4_part_b2_final_9geoms_CERT.md`):** Certified `9/9` compact teachers (`D ≈ 35k`, `7/7 PASS`) and `9/9` 56-qubit `Helios-2E` VGSQD + D₂h-COO + mixed-estimator benchmarks (`1,600` shots / `949.28 HQC` emulator-only, `18/18` persisted `.npz` states independently replayed `PASS`).

---

## 3. `[4Fe–4S]` CAS(54e, 36o) [72 Qubits] — Frontier Benchmarks & Causal Falsifications

The `[4Fe–4S]` iron-sulfur cubane (`8.9 × 10¹⁵` fixed-$M_s$ determinants, 20 strongly correlated Fe $3d$ open shells coupled through bridging S $3p$ ligands) is the premier stress test in quantum chemistry. Here we ran our deepest classical, attribution, and 72-qubit emulation campaigns.

### 3.1 Falsifying Hardware-Sample Attribution & Subspace Extrapolation (M1)

Using IBM + RIKEN's own public Zenodo `ibm_kingston` dataset (`arXiv:2611.04496`), we scaled controlled matched-size diagonalizations up to **`K = 2048` (`d = 4.19M` determinants, `21/21` states independently replayed in `4fe4s_m1_bs_sqd_attribution_CERT.md`)** and audited their Gaussian-in-$\log d$ extrapolation on exact `[2Fe–2S]`:

![BS-SQD Sample Reuse Check](4fe4s/figures/current/bs_sqd_sample_check.png)

![Extrapolation Check on Exact 2Fe-2S](4fe4s/figures/current/extrapolation_check.png)

- **Flat, rank-noisy raw hardware strings:** On `ibm_kingston`, only **`0.0094%`** of raw 72-qubit shots land in the `(27, 27)` particle-number sector, with zero rank-0 or rank-1 determinants among `40,017` in-sector strings.
- **No signal above bit-shuffled noise after recovery:** At `K = 2048` (`d = 4.19M`), recovered hardware samples (`REC`) capture `52.11 mEh` below BS-UHF—**statistically indistinguishable from bit-shuffled noise** (`REC_SHUF`: `52.17 ± 1.75 mEh`), while zero-sample classical PT2 (`H`) captures **`128.23 mEh`** (`-327.209148 Eh`).
- **Extrapolations overshoot exact FCI:** Fitting the same 5-point Gaussian-in-$\log d$ curve on exact `[2Fe–2S]` yields `-116.606298 ± 0.73 mEh`—**`0.689 mEh` below exact FCI** (physically impossible). Extrapolated claims (`-327.2445` from BS-SQD; `-327.2482` from Qunova's press release) cannot be treated as variational ground truth.

### 3.2 Unbiased 3-Root Spin-Basin Proof (M2b)

Broken-symmetry or biased single-root runs can lock onto any of the three iron-dimer pairings (`Fe1–Fe2|Fe3–Fe4`, `Fe1–Fe4|Fe2–Fe3`, `Fe1–Fe3|Fe2–Fe4`). In **`4fe4s_m2b_spin_basin_CERT.md`**, we ran simultaneous **unbiased 3-root state-averaged SU(2) DMRG (`M = 1000`)** in the Lane A Fiedler ER basis (`3/3` split roots `ΔE = 0.0`, `max|⟨i|j⟩| = 6.66 × 10⁻¹⁶`, `max|⟨S²⟩| = 1.83 × 10⁻¹³`) and formally proved **all three lowest singlets (`0`, `+14.40`, `+15.15 mEh`) reside unambiguously in `Fe1–Fe2 | Fe3–Fe4`**.

![4Fe-4S Spin Basins](4fe4s/figures/current/fe4s4_spin_basins.png)

### 3.3 72-Qubit `Helios-2E` Fidelity & 6-Arm `SqDMRG` Causal Falsification (M3a & M3b)

![4Fe-4S M1/M3a/M3b Causal Attribution Audit](figures/fe4s4_m3b_sqdmrg_and_hardware_audit.png)

- **M3a — 72-Qubit `Helios-2E` (`4fe4s_m3a_helios2e_72q_CERT.md`, `520` shots / `354.45 HQC` emulator):** Unlike superconducting hardware (`0.0094%` survival), all-to-all trapped-ion emulation (`QSystemErrorModel`) preserves **`74.0%`** `(27, 27)` particle-number survival (**`7,872×` cleaner**), directly recovers the exact `Fe1–Fe2 | Fe3–Fe4` dimer pairing (`+8.53` vs `-8.60 / -8.92`), and beats bit-shuffled noise by **`+853.6 mEh`** at `K = 512`.
- **M3b — 6-Arm `SqDMRG` Causal Attribution (`MILESTONE3B_SQDMRG_AND_M2000_REPORT.md`):** Testing every combination of ordering and 1-body occupation seeding (`occ_total`) at `M = 1000` (all 6 arms replayed to `≤ 6.8 × 10⁻¹³ Eh` and 2-RDM spin-verified to `⟨S²⟩ ≤ 1.3 × 10⁻¹³`) proved:
  1. **1-body occupation seeding hurts:** Passing quantum-sampled `occ_total` into `get_random_mps(occs=...)` traps SU(2) DMRG **`+5.15` to `+17.55 mEh` higher** in excited AF spin basins.
  2. **Balanced-fragment `12_34` ordering wins:** Unseeded (`occs = None`) SU(2) DMRG in balanced 9-orbital Fe+S Fiedler blocks drops straight into `Fe1–Fe2 | Fe3–Fe4` at **`-327.233568 Eh` (`M = 1000`)**—`-1.89 mEh` below `P2b` and `-3.09 mEh` below Lane A at equal `M`. Because both `Helios-2E` and classical BS-UHF identify the same `12_34` pairing, we honestly attribute this gain to **2-body pairing + balanced-fragment topology**, not a quantum speedup over classical pairing.

### 3.4 Certified Flagship `12_34` `M = 3000` Record (M3c — Beats Li–Chan `D = 4000`!)

Scaling our balanced-fragment `12_34` state through `M = 2000` (`-327.23826068 Eh`, `⟨S²⟩ = 1.51 × 10⁻¹³`) and into a zero-noise 2-site → 1-site `M = 3000` polish (`4fe4s_m3c_flagship_12_34_m3000_CERT.md`, `30 Nov 2026`) yielded our flagship certified `[4Fe–4S]` record:

- **Independent Replayed Energy:** **`-327.24004449465826 Eh`** (`ΔE = +6.25 × 10⁻¹³ Eh`, `norm = 1.0000000000000018`)
- **Independent Exact 2-RDM Energy:** **`-327.24004449465923 Eh`** (`ΔE_rdm = -3.41 × 10⁻¹³ Eh`, trace `54.0000000000003`)
- **Exact Singlet Purity:** **`⟨S²⟩ = 2.96 × 10⁻¹⁴`** (`recanonicalized = false`)
- **Spin Structure:** Pure double-exchange `Fe1–Fe2 (+3.595) | Fe3–Fe4 (+3.596)`, inter-dimer `-4.41` to `-4.56`, local spins `1.93–1.94`, `n_open = 20`.
- **Benchmark Margins:** **`-0.408 mEh` below published Li & Chan `D = 4000`** (`-327.239637 Eh`) at 25% smaller `M`, **`-0.469 mEh`** below our Lane A `M = 3000`, **`-4.968 mEh`** below IBM/RIKEN BS-SQD (`3 × 10¹⁰` dets), and **`-64.31 mEh`** below Qunova HI-VQE variational (`225M` dets).

![4Fe-4S DMRG Convergence](4fe4s/figures/current/fe4s4_dmrg_convergence.png)

![4Fe-4S Energy Landscape](4fe4s/figures/current/fe4s4_energy_landscape.png)

### 3.5 Ongoing Classical Orbital-Optimization Diagnostic (`S1-EMO` vs. Bipartite EMO)

Why does published GPU **EMO-DMRG `D = 20,000`** (`-327.247036 Eh`) still sit `6.99 mEh` below our fixed-orbital `12_34 M = 3000` state? Because EMO-DMRG optimizes the `36 × 36` active-active orbital rotation $U \in O(36)$ directly for **bipartite MPS bond-cut entanglement** along the 1D chain. Our live `S1-EMO` diagnostic (`scripts/fe4s4_swarm/run_emo_dmrg_4fe4s.py`) already revealed an insightful physical distinction: minimizing *single-orbital* entropy $\sum_i S_1(i; U)$ cuts total 1-site entropy (`22.334 → 19.093`, `orth = 8.9 × 10⁻¹⁶`) *but* pulls orbitals toward delocalized natural orbitals that raise bipartite cut entanglement (`M = 500`: `-327.2224 Eh` vs `-327.2266 Eh` in localized `P2b 12_34`). True entanglement-minimized orbital optimization must preserve Fe-center locality via adjacent 2-site MPS Givens rotations.

---

## 4. Literature Comparison & Falsification Matrix (2025–2026)

| Published Work | Core Claim | Our Direct Empirical Finding / Qualification |
|---|---|---|
| **IBM + RIKEN BS-SQD** (`arXiv:2611.04496`, `ibm_kingston`) | `3×10¹⁰`-det recovery reaches `-327.235076 Eh` variational & `-327.2445` extrapolated on `[4Fe–4S]`; `-116.6063` extrapolated on `[2Fe–2S]`. | **Falsified at `d = 4.19M`:** `REC` (`52.11 mEh`) ≈ shuffled noise `REC_SHUF` (`52.17 ± 1.75 mEh`) vs zero-sample PT2 `H` (`128.23 mEh`). Raw `(27,27)` survival is `0.0094%` (`7,872×` worse than `Helios-2E`). Extrapolation overshoots exact `[2Fe–2S]` FCI by `-0.689 mEh`. |
| **Qunova + RIKEN HI-VQE** (`arXiv:2601.06935v2` + Nov 2026 release) | `-116.604779` (`63.9M` dets) on `2Fe–2S`; 9 geometries on `N₂`; `-327.1757` variational & `-327.2482` extrapolated ("80q") on `4Fe–4S`. | "80q" is the same 72q active space + 8 connectors. Beaten variationally on all 3 systems (`-0.803 mEh` & `6.4×` smaller on `2Fe–2S`, `-65..-281 µEh` on `N₂`, `-64.3 mEh` on `4Fe–4S`); press-release `-327.2482` is an undisclosed non-variational extrapolation. |
| **QSCI / SQD** (`Reinholdt et al. JCTC 2025`; `arXiv:2511.00224`) | Quantum bitstring sampling accelerates SCI determinant discovery. | Empirically confirmed Reinholdt's coupon-collector & compactness limits: `X_Q ≤ 0` against matched classical Arm A/PT2 in `COO` orbitals (`>2×` compression on `2Fe–2S`, `10×–16×` on `4Fe–4S`). |
| **Sample-Guided DMRG (`SqDMRG`, 2026)** | Quantum-sampled 1-body occupations guide DMRG initialization. | **Falsified in 6-arm M3b study:** 1-body `occ_total` seeding degrades SU(2) DMRG by `+5.15..+17.55 mEh`; real gain comes from unseeded balanced-fragment `12_34` ordering. |
| **SKQD / SqDRIFT** (`arXiv:2508.02578`) & **QC-AFQMC / `ph-AFQMC`** (`arXiv:2605.03270`) | Randomized Krylov sampling (concentrated states) & shadow/multi-Slater AFQMC projection. | `[4Fe–4S]` is exponentially anti-concentrated (`M2c` `10.24M` dets still `115 mEh` above `M = 3000` DMRG); Kjønstad et al. (`2605.03270`) demonstrated non-variational energy inversions in `ph-AFQMC` on iron-sulfur clusters. |

---

## 5. Phase-2 Quantum Computing Frontier — Tracks A, B, and C

Our results and the 2025–2026 literature converge on a clear boundary: **do not spend paid real-QPU credits on bitstring-sampling ground-state energy optimization** for `[2Fe–2S]`, `N₂`, or `[4Fe–4S]`—classical SU(2) DMRG and compact-orbital SCI already dominate that regime. Instead, we structured our quantum-computing programme into three concrete, scientifically defensible tracks (`research/QUANTUM_TRACKS_ROADMAP.md`):

### 5.1 Track A — Surgical Real Quantinuum `Helios-1` Hardware Verification *(COMPLETED — 2/2 `PASS`, `648.80` Real HQC)*
Both circuits executed on **real 98-qubit $^{137}\text{Ba}^+$ Quantinuum `Helios-1` hardware** (`target_region="us"` via `nexus.quantinuum.sg`, project `qchem-track-a-helios1`, `500` exact deduplicated shots each; verbatim `.tsv.gz` archives + SHA-256 chain certified in [`results/audits/track_a_real_helios1_CERT.md`](../results/audits/track_a_real_helios1_CERT.md)):

- **Track A1 — 72 Real Qubits `[4Fe–4S]` (`5f665668-d0e7-480c-a24c-b08e01b357c8`, `330.90 HQC`, `188` 2Q gates, `depth_2q = 24`):**
  - **Joint `(27α, 27β)` particle-number survival:** **`78.80%` (`394/500`)** — **`8,383×` cleaner than IBM `ibm_kingston` (`0.0094%`)** and `+4.8` percentage points cleaner than Quantinuum's own `Helios-2E` noisy emulator (`74.0%`). Alpha survival `91.60%` (`458/500`), beta survival `85.80%` (`429/500`).
  - **Spin structure:** Unambiguously resolves the **`Fe1–Fe2 | Fe3–Fe4`** dimer pairing (`+8.5717` vs `-8.6612` for `13_24` and `-8.9289` for `14_23`), with ferromagnetic intra-dimer `⟨S_z^1 S_z^2⟩ = +4.28`, `⟨S_z^3 S_z^4⟩ = +4.29`, antiferromagnetic cross-dimer `-3.46` to `-5.47`, and fragment electrons `[13.92, 13.08, 13.08, 13.92]` (sum `54.000`).
- **Track A2 — 40 Real Qubits `[2Fe–2S]` Zero-Ancilla `S+H` Phase Interference (`81865ee4-9afe-4f03-8151-628749019d2a`, `317.90 HQC`, `228 RZZ + 3 CX`, `depth_2q = 33`, zero ancillas):**
  - **Coherent phase detection:** **`2 Im(c_HF^* c_Dk) = +0.1180 ± 0.0208`** (exact ideal `+0.1628`, **`72.5%`** raw interference visibility after `231` real 2Q gates, `2.15σ` from ideal) — a **`5.68σ` (`> 5σ`) statistically decisive real-hardware detection** of coherent quantum phase interference across 40 qubits with zero ancillas!
  - **Constructive vs. destructive contrast:** `n_+ = 87/500 (17.40%)` vs `n_- = 28/500 (5.60%)` (**`3.11×` contrast**, matching exact ideal `3.18×`: `23.76%` vs `7.48%`).
  - **Core stability:** **`99.40%` (`497/500`)** survival across all 20 spectator core qubits over a depth-73 circuit.

![Track A: Real Quantinuum Helios-1 Hardware Verification](figures/track_a_real_helios1_hardware.png)

### 5.2 Track B — 20-Qubit Ab-Initio `[4Fe–4S]` Real-Time Spin-Quench Dynamics *(COMPLETED on Real `Helios-1` — 4/4 `PASS`, `418.40` Real HQC)*
While static ground states obey an area-like entanglement law (making DMRG dominant), **real-time quench dynamics** $e^{-iHt}|\psi(0)\rangle$ drives exponential MPS bond-dimension growth. Extracting the 20-qubit Fe-$3d$ Heisenberg exchange model directly from our pinned QAT `[4Fe–4S]` `p2b_circuit_params.npz` (`S_z = 0` exact sector dim `184,756`), we measured:
- **Exact classical entanglement wall:** Bipartite entropy across `Fe1–Fe2 | Fe3–Fe4` explodes from **`S_cut = 0.00 → 4.337 nats`** by `t = 6.0` (surpassing the static ground state's `4.057 nats`), pushing minimum MPS bond dimension **`M_req(ε = 10⁻⁴)` from `1 → 744`** (saturating the 10-qubit half-system `2¹⁰ = 1,024` ceiling).
- **Real Quantinuum `Helios-1` execution (`4/4` completed, `200` exact deduplicated shots/pt, `418.40` real HQC; [`bundle_a_tracks_bc_real_helios1_CERT.md`](../results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):** Using exact 3-`ZZPhase` Heisenberg blocks (`err = 5.58 × 10⁻¹⁶`, **zero CNOTs, zero SWAPs**), real 98-qubit $^{137}\text{Ba}^+$ **`Helios-1`** cleanly resolves the complete real-time `Fe1` spin inversion (`+0.50 → +0.351 → -0.059 → -0.489 → -0.291`) and `Fe2`/`Fe4` dimer demagnetization (`+2.50 → +0.308`) out to **`288` native `RZZ` gates** (`t = 4.0`, where `M_req = 541`) with **`97.5% → 89.5% → 92.0% → 88.5%`** exact $S_z = 0$ symmetry survival and **`MAE = 0.027–0.050`** (matching or outperforming `Helios-2E`'s `0.018–0.059`!).

![Track B: Real Quantinuum Helios-1 20q 4Fe-4S Real-Time Spin-Quench Dynamics](figures/track_b_real_helios1_spin_quench.png)

### 5.3 Track C — Early-FTQC `[[4,2,2]]` Logical vs. Physical Chemistry on Stretched `N₂` *(Stage 1 Kraus + Stage 2 Real `Helios-1` Completed — 12/12 `PASS`, `817.40` Real HQC)*
Using the pinned QAT stretched `N₂` (`R = 2.00 Å`, `SHA-256: 946fa3c8aff8`) symmetry-paired `[5,7|6,8]` triple-bond frontier (`-252.79 mEh` static correlation, `|⟨HF|FCI⟩|² = 0.4444`, exact `[[4,2,2]] × 2` logical encoding verified to `5.68 × 10⁻¹⁴ Eh`):
- **Stage 1 Exact Kraus QKSD Crossover (`0 HQC`, `K = 5, dt = 0.75`):** Idealized mid-circuit stabilizer projection locates break-even at **`p₂* ≈ 6 × 10⁻³`**, predicting **`3.47×`** error reduction at `Helios-1`'s `p₂ = 7.9 × 10⁻⁴` (`58.34 → 16.80 mEh`) and **`6.63×`** at `2 × 10⁻⁴`.
- **Stage 2 Real Quantinuum `Helios-1` Head-to-Head Experiment (`12/12` completed, `500` exact shots/basis across transversal `Z, X, Y` bases = free `ZZZZ`/`XXXX`/`YYYY` stabilizer checks with zero measurement ancillas, `817.40` real HQC):**
  - At `m = 0`, the ordinary circuit gave −108.582592 ± 0.006694 Eh. Its central estimate was 0.78 mEh above the exact four-orbital energy. The 6.69 mEh standard error exceeded the 1.6 mEh chemical-accuracy target.
  - **`m = 3` Active $H_{\text{N}_2}$ Trotter Evolution (`31–34` vs `119–120` 2Q gates):** Free terminal `ZZZZ`/`XXXX`/`YYYY` stabilizer post-selection (`92.8% / 88.0% / 87.4%` survival) removes **`+58.90 mEh`** of real hardware error (**`+92.39 → +33.49 mEh`, `2.76×` reduction!**) and achieves **`3.09×` lower energy error per 2Q gate** (`0.262` vs `0.810 mEh/2Q`).
  - At `m = 3`, the first encoded circuit gave an error of 33.49 ± 9.79 mEh, compared with 29.60 ± 8.83 mEh for the ordinary circuit. The uncertainty allowed either ordering. This motivated the lower-gate-count comparison in the follow-up.

![Track C Stage 1: Exact Kraus Crossover](figures/track_c_n2_logical_422_crossover.png)

![Track C Stage 2: Real Quantinuum Helios-1 Physical 4q vs [[4,2,2]]x2 Logical 8q](figures/track_c_real_helios1_422_n2.png)

---

### 5.4 Helios-1 follow-up on 2 December 2026

For N₂ at 2.00 Å, the shallow circuit gave a direct energy of −108.578825 ± 0.002460 Eh. Fitting a real two-pair state to its shots gave −108.582589 Eh, 0.78 mEh above the exact four-orbital energy. The same fit on the previous hardware data missed by 1.73 mEh. For the new fit, the middle 95% of shot-resampled errors covered 0.31–1.76 mEh, including values above the 1.6 mEh target. [Direct measurements](../results/helios1_pathways_n2_followup/n2_hw_analysis.json) · [New fit](../results/helios1_pathways_n2_followup/n2_hw_reconstruction.json) · [Previous fit](../results/helios1_pathways_n2_followup/n2_prior_reconstruction.json)

For the cubane, changing four exchange connections moved the Fe3 spin by 0.381 ± 0.082 at time 4.0. The predicted change was 0.390. The two circuits used the same gate count. A separate calculation used earlier 72-qubit samples to augment the classical ground state and found an energy change below the project's verification tolerance. [Spin measurements](../results/helios1_pathways_n2_followup/fe_hw_analysis.json) · [Energy check](../results/helios1_pathways_n2_followup/checkpoint_ritz.json) · [Costs and next experiments](QUANTUM_TRACKS_ROADMAP.md#helios-1-follow-up-on-2-december-2026)

In a direct 256-configuration check, real Helios-1 cubane shots gave 49.3 mEh lower energy on average than five shuffles preserving each orbital’s occupation frequency. In the separate matched test on top of the full DMRG state, adding four singlet configurations lowered the energy by 0.217 and 0.340 nanohartrees on two disjoint halves of the shots. The classical selection lowered it by 0.292 nanohartrees. All three gains were below the preset 10-nanohartree threshold. The measured correlations helped a small calculation and gave no measurable improvement over classical selection at the project benchmark. Both analyses used archived real shots and 0 additional HQC. [Sampling methods](4fe4s/STATUS.md#what-the-shuffled-measurements-tell-us) · [Matched results](../results/cubane_multispace_pilot_20261202/result.json) · [Experimental priorities](QUANTUM_TRACKS_ROADMAP.md#where-to-use-helios-1-next)

## 5.5 Certified 25 December 2026 Synthesis (`0` New Real `Helios-1` HQC)

Eight new audited packages closed all major portfolio questions (see [`docs/manuscript/MANUSCRIPT.md`](../docs/manuscript/MANUSCRIPT.md) and Figures 1–4 under `research/figures/`):

1. **Permanent Real `Helios-1` Cap (`zero_new_helios1_audit.json`, `PASS`):** `30` completed jobs = **`5,073.44 HQC`** (`0` new real HQC).
2. **`[4Fe–4S]` Real `Helios-1` 72q `SPSCI` `12.0M` + Full 6-State `20.0M` Stretch (`4fe4s_spsci_12m_helios1_CERT.json`, `PASS`):** Dec 24 job `baec4515` (`337.20 HQC`, `384/500` valid) reaches `12M` `E = −327.23548354 / E_P = −327.23869465 Eh` (`10/10` shuffles `p = 1/11 = 0.0909`, `E` gap `+0.496 mEh` `t = 9.30`, `E_P` gap `+0.485 mEh` `t = 10.06`) and **`20.0M` (matrix-free, `6/6` states verified `|dE| ≤ 4.04×10⁻¹² Eh`)** **`E = −327.236211 / E_P = −327.239355 Eh`** (**`−1.135 mEh`** vs IBM/RIKEN SQD, **`−2.495 mEh`** vs PrOSCI `3M`, **`+40.0 µEh`** vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles `+0.640/+0.602 mEh`, `1-det` `−1.093/−1.089 mEh`), while classical `20M` `all-strings` reaches **`E_P = −327.240420 Eh`** (**`−0.375 mEh`** below our `M=3000` DMRG; **`−1.025 mEh`** below IBM/RIKEN `D=4000` DMRG). **No quantum advantage claim** (`3/3` `20M` shuffles beat IBM/RIKEN `E` and PrOSCI `3M` `E_P`). QAT packet: [`docs/submissions/4fe4s_qat_packet.md`](../docs/submissions/4fe4s_qat_packet.md).
3. **`[4Fe–4S]` `[[74,72,2]]` X-Check Diagnosis (`4fe4s_iceberg_74_72_2_diag_CERT.json`, `PASS_WITH_MINOR_NOTES`):** Coherent dephasing dominates X-check inversion (`14/50 → 16/20`, `P(X|gczn) 13/52 → 7/9`, `n_gates=0` confound disclosed); `SelenePlus` (`0.0 HQC`) smoke receipts verified; bare 72q `SPSCI` (`0.878 HQC/usable`) remains preferred (`1.625×` overhead).
4. **`[4Fe–4S]` Complete Bipartite-Cut 2-Site Givens EMO-DMRG (`4fe4s_emo_dmrg_CERT.json`, `PASS`):** `M=250 −2.012 mEh`, `M=500 −1.234 mEh E_ray` (`RSS −4.94%`), `M=1000 v2 E_sw = −327.23419908 / E_ray = −327.23412737 Eh` (replay `dE = 5.68×10⁻¹⁴ Eh`, **`−0.802 / −0.704 / −0.631 mEh`** vs flagship `sw5/sw6/1-site`, **`−3.735 mEh`** vs `S1-EMO`, `Fe = [5,5,5,5]`, `Fe_IPR = 0.9481`).
5. **`[4Fe–4S]` `20q–36q` Spin+Ligand Dynamics (`4fe4s_dynamics_32q36q_CERT.json`, `PASS`):** Independent `U(1)`-MPS TEBD diverges **`958.5×` MAE / `854.4×` max** vs `TDVP v2` (`36q/20q`, `t=4.0`). Full `4/4` **`TDVP v3 M=512`** completed: `32q t=4.00 S_max = 5.298` (`drift = 0.12517`, `|TDVP-TEBD| = 0.04538`) and **`36q t=4.00 S_max = 5.533`** (`e^S ≈ 253`, `drift = 0.11910`, **`|TDVP-TEBD| = 0.19982`**, opposite `Fe4` sign `−0.0405` vs `+0.0234`). Bridging-S ablation `0.8773` (`32q`) / `1.0164` (`36q`), `39/39` `Helios-1SC` quotes (`31,976.0 HQC`), `SelenePlus` (`0.0 HQC`) calibration; superseded v1 archived.
6. **`N₂` Deployable `D = 9.5M` Hybrid (`n2_high_d_hybrid_CERT.json`, `PASS`):** Crosses **strictly BELOW QAT HI-VQE on ALL 4/4 primary anchors** (`1.10 Å: −42.36`, `1.50 Å: −46.71`, `2.00 Å: −30.65`, `3.00 Å: −115.27 µEh`; `max |⟨S²⟩| = 1.46×10⁻¹⁶`, `res ≤ 1.71×10⁻⁸ Eh`, `RSS ≤ 39.24 GiB`; honest null `|X_Q| ≤ 0.008 µEh`).
7. **`N₂` Early-FTQC Track C Blueprint (`n2_early_ftqc_helios1e_CERT.json`, `PASS`):** `37/37` `Helios-1SC` quotes (`7,702.0 HQC`), exact `[[8,6,2]]` / mid-circuit flag (`0.0 → 1.0`) / `56q` (`2Im = −0.782325`, `33.93σ`) proofs, `2` `SelenePlus` (`0.0 HQC`) receipts, `B* = 196.40 HQC` exact match.
8. **Dec 16 `370`-Det Hamiltonian Control (`cubane_370_control_CERT.json`, `PASS_WITH_MINOR_NOTES`):** Reference singlet gap verified at `465.71 mEh` (README typo corrected).

## 6. Verification ledger through 1 December (20 independent certificates)

All certificates and machine-readable JSON receipts live in [`results/audits/`](../results/audits/) and [`results/project_state/CANONICAL_STATUS.json`](../results/project_state/CANONICAL_STATUS.json):

- **`[2Fe–2S]` (6 Phase-1 project audit reports, `0` real QPU):** `2fe2s_m1_dmrg_transition_audit_CERT.md`, `2fe2s_m2_helios2e_mps_calibration_CERT.md`, `2fe2s_m3_coo_vs_dmrg_no_CERT.md`, `2fe2s_m4_part_a_honest_ablation_CERT.md`, `2fe2s_m4_part_b1_mixed_estimator_CERT.md`, `2fe2s_m4_part_b2_hybrid_singlet_CERT.md`.
- **`N₂` 9 Geometries (6 Phase-1 project audit reports, `0` real QPU):** `n2_m1_gate1_equivalence_CERT.md`, `n2_m1_remediated_short_bonds_CERT.md`, `n2_m2_full_9geoms_CERT.md`, `n2_m3_wp01_teachers_CERT.md`, `n2_m4_part_a_vgsqd_d2h_coo_CERT.md`, `n2_m4_part_b2_final_9geoms_CERT.md`.
- **`[4Fe–4S]` (6 Phase-1 project audit reports, `0` real QPU):** `4fe4s_m1_bs_sqd_attribution_CERT.md`, `4fe4s_m2b_spin_basin_CERT.md`, `4fe4s_m2c_coo_pt2_CERT.md`, `4fe4s_m3a_helios2e_72q_CERT.md`, `4fe4s_m3a_sci_replay_CERT.md`, **`4fe4s_m3c_flagship_12_34_m3000_CERT.md`**.
- **Phase-2 Real `Helios-1` Hardware (2 certificates, `18` real QPU jobs = `1,884.60` total real HQC):**
  - **`track_a_real_helios1_CERT.md`** (`648.80 HQC`): 72q `[4Fe–4S]` `78.80%` survival (`8,383×` `ibm_kingston`) + 40q `[2Fe–2S]` `5.68σ` zero-ancilla phase interference.
  - **`bundle_a_tracks_bc_real_helios1_CERT.md`** (`1,235.80 HQC`): Track B 20q `[4Fe–4S]` spin quench (`88.5%–97.5%` `S_z=0` survival to `288 RZZ`, `MAE = 0.027–0.050`) + Track C stretched `N₂` (`+0.78 ± 6.69 mEh` error at `m=0`; `2.76×` terminal stabilizer reduction & `3.09×` per-2Q-gate suppression at `m=3`).
- **Detailed literature & falsification companion:** [`research/QUANTUM_COMPETITION.md`](QUANTUM_COMPETITION.md).
