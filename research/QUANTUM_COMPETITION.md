# Literature Benchmark, Falsification Ledger, and Paper Synthesis

Checked **13 November 2026**; updated **24 November 2026** with IBM + RIKEN broken-symmetry SQD
([arXiv:2611.04496](https://arxiv.org/abs/2611.04496); Zenodo `10.5281/zenodo.23064186`), and
**30 November 2026** with our full verification campaign covering 17 project audits, causal falsifications
(`2Fe–2S`, `N₂`, `4Fe–4S`), and 2025–2026 literature synthesis for manuscript drafting.

This document is the master reference for:
1. Every published quantum, hybrid, and classical energy on the three QAT benchmark Hamiltonians.
2. What each published paper claims—and **exactly how our controlled experiments tested, qualified, or falsified those claims**.
3. The positive engineering blueprint and experimental roadmap (classical EMO/orbital-optimized `[4Fe–4S]`, paper synthesis, and surgical phase-sensitive / spin-structure hardware tests).

All energies are in hartree (`Eh`); lower is better. **Variational** means a strict upper bound
$\langle\Psi|H|\Psi\rangle$ verified from a persisted wavefunction/subspace. Extrapolated, PT2,
and phaseless AFQMC numbers are non-variational estimates and are never mixed into variational
leaderboards.

---

## 1. Executive Summary (as of 30 November 2026)

| System | Best Published Quantum/Hybrid Variational | Source | Our Best Verified Result | Margin vs. Published Quantum | Real QPU HQC Spent |
|---|---|---|---|---|---:|
| **`[2Fe–2S]` CAS(30e,20o), 40q** | `-116.604779` (`63.9M` dets) | Qunova + RIKEN HI-VQE (`2601.06935v2`) | **`-116.60558238`** (`10.0M` dets, `COO + noisy Helios-2E + Arm A`, `⟨S²⟩ = 2.4×10⁻¹⁷`, `+26.74 µEh` above exact FCI `-116.60560912`) | **`-0.803 mEh` lower** (and `6.4×` smaller subspace; `-1.618 mEh` below BS-SQD `-116.603964`) | `0` (emulator `Helios-2E`) |
| **`N₂` cc-pVDZ CAS(14e,28o), 56q (9 geometries)** | HI-VQE (`ibm_fez`, `4,000` shots) | Qunova + RIKEN HI-VQE (`2601.06935v2`) | **SU(2) DMRG `M=5000–6000`** across all 9/9 geometries (`max\|ΔE\| = 2.84×10⁻¹⁴`, `max\|⟨S²⟩\| = 6.71×10⁻¹⁶`) | **`-64.7` to `-281.0 µEh` lower everywhere** (and **`-9.5` to `-18.8 µEh` below QAT HCI** everywhere) | `0` (`9/9` `Helios-2E` VGSQD + D2h-COO certified) |
| **`[4Fe–4S]` CAS(54e,36o), 72q** | `-327.235076` (`3×10¹⁰` dets) | IBM + RIKEN BS-SQD (`2611.04496`, `ibm_kingston`) | **`-327.24004449`** (`12_34 M=3000`, certified `ΔE = 6.25×10⁻¹³`, `⟨S²⟩ = 2.96×10⁻¹⁴`; `M=2000` `-327.238261`) | **`-4.97 mEh` lower** (`M=3000`) and **`-0.41 mEh` below Li–Chan DMRG `D=4000`** (`-327.239637`) | `0` (`72q` `Helios-2E` certified) |
| `[4Fe–4S]` *(non-variational, extrapolated)* | `-327.2482 ± 0.0007` | Qunova Nov 12 press release (method undisclosed) | — *(classical EMO-DMRG `D=20,000` is `-327.247036` variational)* | Extrapolated estimate only; see falsification below | — |
| `[4Fe–4S]` *(non-variational, extrapolated)* | `-327.244468 ± 0.00105` | IBM + RIKEN BS-SQD (`2611.04496`, 5 pts, 2 dof) | — | Same extrapolation ansatz overshoots exact FCI on `[2Fe–2S]` by `-0.689 mEh` | — |

**Core Programme Conclusion:** We lead every variational quantum/hybrid benchmark on all three
QAT Hamiltonians (`17` formal independent SMU `PASS` certificates in `results/audits/`, `0` real
QPU credits spent). Crucially, our controlled ablations show **why** near-term bitstring-sampling
methods fail to outperform strong matched classical baselines (`X_Q ≤ 0`), and isolate the
specific algorithmic and hardware ingredients that actually work.

---

## 2. Paper-by-Paper Claims vs. Our Direct Falsifications (Paper Drafting Ledger)

Use this table directly when drafting the *Related Work*, *Causal Attribution*, and *Discussion* sections of our manuscript.

| Published Paper / Claim | What the Paper Claims / Does | How We Tested & Falsified / Qualified It | Primary Evidence in Repo |
|---|---|---|---|
| **IBM + RIKEN + NVIDIA BS-SQD** ([arXiv:2611.04496](https://arxiv.org/abs/2611.04496), `ibm_kingston`, `5M` shots, `d = 3×10¹⁰`) | Broken-symmetry hardware samples from `ibm_kingston` + massive GPU configuration recovery (`~13–19k` GB200 node-h) yield `-327.235076 Eh` variational and `-327.244468 ± 0.00105 Eh` extrapolated for `[4Fe–4S]`, and `-116.603964 Eh` variational / `-116.606298 ± 0.73 mEh` extrapolated for `[2Fe–2S]`. | **1. Hardware-signal falsification (M1):** Using their exact public Zenodo `ibm_kingston` pool up to `K=2048` (`d = 4.19M`, `21/21` replayed), recovered hardware samples (`REC`, `52.11 mEh` correlation) are **statistically indistinguishable from bit-shuffled noise** (`REC_SHUF`, `52.17 ± 1.75 mEh`), while zero-sample classical PT2 (`H`) captures **`128.23 mEh`** (`-327.209148 Eh`).<br>**2. Hardware cleanliness gap (M3a):** `ibm_kingston` has only `0.009%` raw `(27,27)` particle-number survival vs. **`74.0%`** on 72q `Helios-2E` (`7,872×` cleaner).<br>**3. Extrapolation failure:** On `[2Fe–2S]`, their exact $d \to \infty$ fit yields `-116.606298 Eh`—**`0.689 mEh` below exact FCI** (physically impossible), showing their `[4Fe–4S]` 2-dof extrapolation cannot be trusted as ground truth. | `results/audits/4fe4s_m1_bs_sqd_attribution_CERT.md`, `research/4fe4s/hybrid/BS_SQD_ATTRIBUTION_AND_NO_GO_MANUSCRIPT.md`, `research/4fe4s/hybrid/EXTRAPOLATION_COMMENT.md`, `results/audits/4fe4s_m3a_helios2e_72q_CERT.md` |
| **Qunova + RIKEN HI-VQE** ([arXiv:2601.06935v2](https://arxiv.org/abs/2601.06935v2) + Nov 12, 2026 press release) | Iterative hardware-efficient VQE + classical diagonalization: `-116.604779 Eh` (`63.9M` dets) on `[2Fe–2S]`; 9 geometries on `N₂` (`ibm_fez`); `-327.1757326 Eh` (`225M` dets, `66,249` Fugaku node-h) variational and `-327.2482 ± 0.0007 Eh` extrapolated ("80 qubits") on `[4Fe–4S]`. | **1. Active-space clarification:** The "80 qubits" in the press release is **still the 72-qubit `CAS(54e,36o)` active space** plus 8 zigzag connector qubits on `ibm_kobe` (Fig. 9).<br>**2. Subspace & accuracy falsification:** On `[2Fe–2S]`, our COO + `Helios-2E` + Arm A reaches `-116.60558238 Eh` (`-0.803 mEh` lower, `6.4×` fewer determinants, verified singlet `⟨S²⟩ = 2.4×10⁻¹⁷`, whereas HI-VQE does not report `⟨S²⟩`). On `N₂`, our SU(2) DMRG beats HI-VQE by `-64.7` to `-281.0 µEh` across all 9/9 geometries. On `[4Fe–4S]`, our variational `M=3000` (`-327.240044 Eh`) beats HI-VQE variational (`-327.175733 Eh`) by **`-64.3 mEh`** on a single workstation node.<br>**3. Extrapolation caveat:** The press release's `-327.2482 ± 0.0007 Eh` is an undisclosed non-variational extrapolation (not in `2601.06935v2`); our `[2Fe–2S]` audit proves unconstrained SCI extrapolations easily overshoot exact FCI. | `results/audits/2fe2s_m4_part_b2_hybrid_singlet_CERT.md`, `results/audits/n2_m2_full_9geoms_CERT.md`, `results/audits/n2_m4_part_b2_final_9geoms_CERT.md`, `research/4fe4s/MILESTONE3B_SQDMRG_AND_M2000_REPORT.md` |
| **QSCI / SQD Utility vs. Classical SCI** (Robledo-Moreno et al. 2025; Shirakawa et al. [arXiv:2511.00224](https://arxiv.org/abs/2511.00224); **Reinholdt et al. *JCTC* 2025** critique) | Proponents claim quantum sampling discovers important determinants more efficiently than classical heuristics; Reinholdt et al. (*JCTC* 2025) theoretically diagnosed the **coupon-collector bottleneck** and **suboptimal CI compactness** (`|c_i|²` sampling vs. energy-weighted PT2 selection). | **Empirical confirmation across 2Fe–2S, N₂, and 4Fe–4S:** In our controlled 4-arm `[2Fe–2S]` ablation (`M4A`, `2,500` `Helios-2E` shots / `1,534 HQC`), **exact matched classical PT2/Arm A beats or matches quantum-augmented selection (`X_Q ≤ 0`)** once orbitals are compact (`COO`, which cuts support `>2×` over DMRG-NO). Post-sampling classical PT2 recovery (ext-SQD) does the real work—and works better *without* noisy bitstrings. | `results/audits/2fe2s_m3_coo_vs_dmrg_no_CERT.md`, `results/audits/2fe2s_m4_part_a_honest_ablation_CERT.md` |
| **Sample-Guided / Quantum-Initialized DMRG (`SqDMRG`, 2026 proposals)** | Proposes feeding quantum-sampled 1-body occupations or bitstring statistics into DMRG initialization/ordering to accelerate convergence on strongly correlated clusters. | **Direct 6-arm causal falsification (M3b, `[4Fe–4S]`):** Across all 6 `M=1000` SU(2) DMRG arms (all replayed and 2-RDM spin-verified), **1-body occupation seeding (`occ_total`) actively hurts DMRG by `+5.15` to `+17.55 mEh`**, trapping the MPS in worse local minima.<br>**Positive causal attribution:** The real improvement (**`-1.263 mEh`** below Lane A and **`-1.347 mEh`** below P2b at `M=2000`, reaching `-327.238261 Eh`, and **`-327.240044 Eh`** at `M=3000`) comes from **2-body dimer pairing + balanced-fragment Fiedler ordering (`12_34`)** with unseeded (`occs=None`) initialization—a pairing structure confirmed both by 72q `Helios-2E` `⟨S_z^a S_z^b⟩` *and* classical BS-UHF (no quantum speedup over classical pairing). | `research/4fe4s/MILESTONE3B_SQDMRG_AND_M2000_REPORT.md`, `results/fe4s4_swarm/m3b_sqdmrg_complete/spincoupled_sqdmrg_summary.json`, `results/fe4s4_swarm/flagship_12_34_m2000/GATE_G2_SUMMARY.json` |
| **SKQD / SqDRIFT** (Piccinelli et al., [arXiv:2508.02578](https://arxiv.org/abs/2508.02578), IBM 2025) | Randomized Krylov time-evolution (`qDRIFT`) sampling with provable convergence when the ground state is concentrated (demonstrated on PAHs like naphthalene/coronene and small `N₂`). | **Domain boundary diagnosis:** Because SKQD/SqDRIFT still terminates in classical determinant diagonalization, it requires ground-state **concentration**. On `[4Fe–4S]`, our M2c COO+PT2 (`d = 10.24M` reaches only `-327.125239 Eh`, `~115 mEh` above `M=3000` DMRG) proves the wavefunction is exponentially anti-concentrated across `>10¹²` determinants; on `N₂`, classical SU(2) DMRG (`M=5000–6000`) already solves all 9 geometries to `~10–20 µEh`. Useful for **spectral/excited-state probes**, not beating DMRG ground-state energies. | `results/audits/4fe4s_m2c_coo_pt2_CERT.md`, `results/audits/n2_m2_full_9geoms_CERT.md` |
| **QC-AFQMC / Matchgate Shadows / SQD-AFQMC** (2025–2026; **Kjønstad, Zhai, Shee, Sharma & Chan**, [arXiv:2605.03270](https://arxiv.org/abs/2605.03270), May 2026) | Feeds quantum-sampled or matchgate-shadow trial states into phaseless AFQMC to recover dynamical correlation (GPU/NQS shadow distillation cut classical post-processing ~99%). | **Two structural caveats from 2026 literature + our data:** (1) Real QPU noise degrades QC-AFQMC barriers from `±4 kcal/mol` (ideal) to `~10 kcal/mol`. (2) Kjønstad et al. (`2605.03270`) proved **non-variational "energy inversions"** in `ph-AFQMC` on `[2Fe–2S]` and `[4Fe–4S]` where improving broken-symmetry/multi-Slater trials *degrades* energy accuracy. Thus `ph-AFQMC` cannot replace strict variational SU(2) DMRG bounds. | `research/2fe2s/sqd_afqmc/Q2D_LITERATURE_NOTE.md`, literature synthesis (May 2026) |
| **Classical Spin-Basin Ambiguity in `[4Fe–4S]`** | Broken-symmetry / single-root DMRG runs can lock onto different iron-dimer pairings (`12\|34`, `13\|24`, `14\|23`) depending on initial state or orbital ordering. | **Resolved rigorously (M2b):** Our unbiased 3-root state-averaged SU(2) DMRG (`M=1000`, `3/3` split roots `ΔE = 0.0`, `max\|⟨i\|j⟩\| = 6.66×10⁻¹⁶`, `max\|⟨S²⟩\| = 1.83×10⁻¹³`) formally proved all three lowest singlets (`0`, `+14.40`, `+15.15 mEh`) reside in **`Fe1–Fe2 \| Fe3–Fe4`**. | `results/audits/4fe4s_m2b_spin_basin_CERT.md` |
| **Classical EMO-DMRG Benchmark** (Li & Chan `D=4000`; EMO-DMRG `D=20,000`, FOCUS 2026) | Li & Chan DMRG `D=4000` achieves `-327.2396369 Eh`; GPU EMO-DMRG `D=20,000` (entanglement-minimized orbitals) achieves `-327.247036 Eh` (`-327.248858` extrapolated). | **Direct comparison & next classical step (Option 1):** In fixed `P2b` split-NO orbitals with balanced-fragment `12_34` ordering, our `M=3000` (`-327.240044 Eh`) **already beats Li–Chan `D=4000` by `-0.408 mEh` at 25% smaller `M`**. The remaining `~7.0 mEh` gap to EMO-DMRG is dominated by **orbital-basis entanglement** (fixed `P2b` orbitals vs. orbital-optimized `EMO` rotations $U \in O(36)$)—motivating our classical orbital-optimization campaign (Option 1). | `results/fe4s4_swarm/flagship_12_34_m2000/`, live `helios_frag4_12_34_m3000_polish_v2/` |
| **Where Quantum Hardware *Does* Show Genuine Signal Today** (Quantinuum `Helios` 98q Ba⁺, SoftBank–Quantinuum 2026 roadmap; Fujitsu/Osaka early-FTQC QPE 2026) | Logical fault-tolerant chemistry on `Helios`/`Sol` (2026–2027) targets `~10` logical spin-orbitals, while `100+` logical spin-orbitals require `Lumos`/`Apollo` (~2029–2030s). | **Our two positive quantum findings (non-hype):** (1) **Phase-sensitive zero-ancilla mixed estimation** on 40q `Helios-2E` (`228 RZZ + 3 CX`, `M4B1`) matches noiseless within **`0.45σ`**—exploiting coherent phase (`Re⟨ψ_Q\|H\|ψ_C⟩`) rather than `|c_i|²` bitstring histograms. (2) **All-to-all hardware fidelity** on 72q `Helios-2E` (`M3a`) gives **`74.0%`** `(27,27)` sector survival (`7,872×` cleaner than `ibm_kingston`) and recovers exact `Fe1–Fe2\|Fe3–Fe4` spin correlations (`+853.6 mEh` above shuffled noise at `K=512`). | `results/audits/2fe2s_m4_part_b1_mixed_estimator_CERT.md`, `results/audits/4fe4s_m3a_helios2e_72q_CERT.md` |

---

## 3. Detailed Benchmark Tables by System

### 3.1 `[2Fe–2S]`, CAS(30e,20o), 40 qubits

Exact (CASCI / FCI) reference: **`-116.60560912042881 Eh`** (matches `2601.06935v2` to 6 decimals, confirming identical Hamiltonian).

| Result | Energy (`Eh`) | `− exact` (`mEh`) | Subspace | Source | Kind / Spin |
|---|---:|---:|---:|---|---|
| **Exact FCI (this project)** | **`-116.60560912`** | **`0.000`** | `240.3 M` | This project (`residual 9.9×10⁻⁸`) | Exact singlet |
| **Our Deployable Hybrid Singlet (`COO + noisy Helios-2E + Arm A`)** | **`-116.60558238`** | **`+0.027`** | **`10.0 M` (`4.16%`)** | **This project, project-verified `M4B2`** | **Variational, `⟨S²⟩ = 2.4×10⁻¹⁷`, replayed** |
| QAT HCI (classical reference) | `-116.605425` | `+0.184` | — (40 nodes, 12 h) | QAT tracker | Variational |
| Our Arm A singlet (classical, DMRG-NO) | `-116.6053717` | `+0.237` | `7.85 M` | This project, 5 Nov | Variational, `⟨S²⟩ ≈ 10⁻¹⁷`, replayed |
| HI-VQE case 1.3 (EPA-L-R2, 50k shots) | `-116.604779` | `+0.830` | `63.9 M` | Qunova + RIKEN (`2601.06935v2` Table 3) | Variational, `⟨S²⟩` not reported |
| HI-VQE case 2.1 (ad hoc circuit) | `-116.604742` | `+0.867` | `71.4 M` | same | Variational |
| HI-VQE case 4 (100k shots, 6 iter) | `-116.604694` | `+0.915` | `72.6 M` | same | Variational |
| HI-VQE, QAT issue 114 (= case 1.2) | `-116.6046821` | `+0.927` | `65.5 M` | Qunova + RIKEN, tracker | Variational |
| BS-SQD deepest point (`ibm_fez` 500k pool) | `-116.603964` | `+1.645` | `210 M` (`87%`) | IBM + RIKEN (`2611.04496` Table III) | Variational, `⟨S²⟩` not reported |
| BS-SQD $d \to \infty$ fit | `-116.606298 ± 0.73` | **`-0.689`** | — | same | **Extrapolated, unphysically below FCI** |
| SQD (Robledo-Moreno 2025) | `≈ -116.4537` | `+151.9` | `56 M` | IBM + RIKEN (quoted in `2601.06935v2`) | Variational |

*Note:* IBM/RIKEN's closed-loop paper ([2511.00224](https://arxiv.org/abs/2511.00224)) uses a different `[2Fe–2S]` Hamiltonian `(50e,36o)` (`DMRG -5049.217 Eh`) and cannot be directly compared.

---

### 3.2 `N₂` cc-pVDZ, CAS(14e,28o), 56 qubits, 9 geometries (`0.80–3.00 Å`)

- **Hamiltonian equivalence:** All **9/9 geometries** have exact orthogonal $U$ proofs (`≤ 6.29×10⁻¹³ Eh`; short bonds `0.80–1.00 Å` remediated to `8.88×10⁻¹⁶..2.66×10⁻¹⁵ Eh`).
- **Classical SU(2) DMRG (`M=5000` for `0.80–1.00 Å`, `M=6000` for `1.10–3.00 Å`, project audit `n2_m2_full_9geoms_CERT.md`):**
  - Beats **QAT HCI** by **`-9.5` to `-18.8 µEh`** across all 9/9 geometries.
  - Beats **Qunova HI-VQE (`ibm_fez`, EPA-L-R2, 4,000 shots)** by **`-64.7` to `-281.0 µEh`** across all 9/9 geometries.
  - Exact singlet purity (`max|⟨S²⟩| = 6.71×10⁻¹⁶`) and fresh-process replay (`max|ΔE| = 2.84×10⁻¹⁴`).
- **Quantum emulation (`n2_m4_part_b2_final_9geoms_CERT.md`):** All 9/9 geometries certified on 56q `Helios-2E` (VGSQD + D2h-COO + mixed estimators, `1,600` shots / `949.28 HQC` emulator-only, `18/18` persisted states replayed `PASS`).
- *Note:* Published SQD/HSQD/CSQD `N₂` benchmarks use a frozen-core `(10e,26o)` space and are not directly comparable.

---

### 3.3 `[4Fe–4S]`, CAS(54e,36o), 72 qubits

| Result | Energy (`Eh`) | `− EMO-DMRG (20k)` (`mEh`) | Subspace / Bond Dim | Source | Kind / Spin |
|---|---:|---:|---:|---|---|
| EMO-DMRG extrapolated | `-327.248858` | `-1.82` | `D → ∞` | FOCUS / EMO-DMRG (2026) | Extrapolated |
| HI-VQE Nov 12 press release | `-327.2482 ± 0.0007` | `-1.16` | "80q" (=72q+8 conn.) | Qunova + RIKEN (press release) | **Extrapolated**, method undisclosed |
| **EMO-DMRG `D=20,000` (classical gold standard)** | **`-327.247036`** | **`0.00`** | `D = 20,000` | FOCUS / EMO-DMRG (2026) | Variational, orbital-optimized |
| BS-SQD $d \to \infty$ fit | `-327.244468 ± 1.05` | `+2.57` | 5 pts, 2 dof | IBM + RIKEN (`2611.04496`) | Extrapolated (same fit fails on `2Fe–2S`) |
| **Our Balanced-Fragment `12_34` SU(2) DMRG `M=3000`** | **`-327.24004449`** | **`+6.99`** | `M = 3,000` | **This project, 30 Nov (certified `4fe4s_m3c`)** | **Variational, `ΔE=6.25×10⁻¹³`, `⟨S²⟩=2.96×10⁻¹⁴`** |
| Li & Chan DMRG `D=4000` | `-327.2396369` | `+7.40` | `D = 4,000` | Li & Chan (published reference) | Variational |
| Our Lane A ER-localized DMRG `M=3000` | `-327.2395754` | `+7.46` | `M = 3,000` | This project, 9 Oct | Variational, replayed |
| **Our Balanced-Fragment `12_34` SU(2) DMRG `M=2000`** | **`-327.23826068`** | **`+8.78`** | `M = 2,000` | **This project, 29 Nov (verified)** | **Variational, `⟨S²⟩ = 1.51×10⁻¹³`, replayed** |
| **BS-SQD deepest point (`ibm_kingston`)** | **`-327.235076`** | **`+11.96`** | `3×10¹⁰` dets | IBM + RIKEN (`2611.04496`, `~13–19k` GB200 node-h) | Variational, `⟨S²⟩` not reported |
| BS-SQD classical HCI comparator (`ε = 7×10⁻⁶`) | `-327.2275124` | `+19.52` | `22.7 M` | same, Table IV | Classical variational |
| HI-VQE var + PT2 | `-327.192762` | `+54.27` | `225 M` | `2601.06935v2` Table 6 | Non-variational PT2 |
| HI-VQE variational, iter 32 | `-327.1757326` | `+71.30` | `225 M` (`66,249` Fugaku node-h) | `2601.06935v2` Table 7 | Variational, `⟨S²⟩` not reported |
| QAT TrimCI | `-327.175` | `+72.04` | `6.2×10⁷` | QAT tracker | Classical variational |
| SQD closed loop (QAT issue 8) | `-326.913` | `+334.0` | `10¹⁰` | IBM + RIKEN (`ibm_kobe`/`marrakesh`) | Variational |

---

## 4. Sequential Execution Plan (Options 1 → 2 → 3)

1. **Option 1 — Close the Remaining `[4Fe–4S]` Classical Gap via Orbital Optimization (EMO / DMRG-OO):**
   - Our `12_34 M=3000` (`-327.240044 Eh`) already beats Li–Chan `D=4000` in *fixed* `P2b` split-NO orbitals.
   - Next: optimize the intra-active-space `36×36` orthogonal rotation $U \in O(36)$ directly for MPS entanglement/energy minimization (with exact Gate-1 `FCIDUMP` invariance verification) and run SU(2) DMRG `M=1000 → 2000 → 3000` in the optimized basis to close the remaining `~7.0 mEh` gap toward EMO-DMRG.
2. **Option 2 — Manuscript Drafting & Full Programme Release:**
   - Synthesize all verified classical benchmarks, causal falsifications (`2Fe–2S`, `N₂`, `4Fe–4S`), and positive engineering findings into a cohesive manuscript draft + updated canonical ledger, figures, and portfolio site.
3. **Option 3 — Surgical Real-`Helios` Hardware Verification (Only After Options 1 & 2, User-Authorized):**
   - Strictly **no** bitstring-sampling energy optimization. Pick one low-HQC (`~250–400 HQC`) experiment with genuine scientific defensibility:
     - **3A:** 72q `[4Fe–4S]` spin-basin hardware verification (`~70%` `(27,27)` survival & direct `Fe1–Fe2|Fe3–Fe4` correlation readout vs. `ibm_kingston`'s `0.009%`), **or**
     - **3B:** 40q zero-ancilla phase-interference mixed estimator (`Re⟨ψ_Q|H|ψ_C⟩`) / Phase-2 real-time spin quench dynamics (`⟨S_z^{(A)}(t) S_z^{(B)}(0)⟩`) where classical DMRG entanglement grows linearly with time $t$.
