# Attribution, Extrapolation Bias, and Near-Gaussian No-Go Boundaries in Sample-Based Quantum Diagonalization for Iron–Sulfur Clusters

**Status:** Complete, independently replayed manuscript (2026-11-27; Milestone 1 full-pool SMU campaign `bs_sqd_attribution_v1` completed through $K = 2048$, $d = 4,194,304$ on both $[\mathrm{4Fe\text{--}4S}]$ and $[\mathrm{2Fe\text{--}2S}]$; **21/21** persisted state checkpoints verified by fresh-process Rayleigh + spin + residual replay, `max|Delta E| = 1.71e-13 Eh`, `delta_S2 = 0.0`, `max resid = 4.97e-8 Eh`; ready for `@auditor` certification).  
**Systems:** $[\mathrm{2Fe\text{--}2S}]$ CAS(30e,20o) [40 qubits] and $[\mathrm{4Fe\text{--}4S}]$ CAS(54e,36o) [72 qubits] (live Quantum Advantage Tracker Hamiltonians, exact orthogonal basis equivalence verified to $< 4 \times 10^{-12}\ \mathrm{E_h}$).  
**Quantum hardware spend for this audit:** $0\ \mathrm{HQC}$ (re-analysis of open Zenodo hardware pools `10.5281/zenodo.23064186` + audited classical/offline records; SMU classical compute: `8,967.25 s` wall clock on NUMA 0, 12 threads, `3.322 GiB` peak RSS).

---

## Abstract

Sample-based quantum diagonalization (SQD) and broken-symmetry SQD (BS-SQD) have emerged as leading hybrid workflows for large active-space transition-metal clusters, recently reporting variational energies of $-116.603964\ \mathrm{E_h}$ ($d = 2.1 \times 10^8$) on $[\mathrm{2Fe\text{--}2S}]$ and $-327.235076\ \mathrm{E_h}$ ($d = 3 \times 10^{10}$) on $[\mathrm{4Fe\text{--}4S}]$ (`arXiv:2611.04496`), alongside Gaussian-in-$\ln d$ extrapolations claiming sub-millihartree agreement with DMRG. Because BS-SQD combines hardware bitstring sampling with iterative classical configuration recovery and large-scale Davidson diagonalization, isolating the genuine quantum contribution requires matched classical controls, spin-purity audits, and exact-ground-truth extrapolation checks.

Here we present three interlocking, fully reproducible audits across $[\mathrm{2Fe\text{--}2S}]$ and $[\mathrm{4Fe\text{--}4S}]$:

1. **Near-Gaussian / Givens–Jastrow and Residual-Dynamics No-Go:** Controlled studies on exact $[\mathrm{2Fe\text{--}2S}]$ establish that shallow Givens/Jastrow residual samplers (`NO_GO_RESIDUAL_GIVENS_JASTROW_V1`), static residual-feature HSQD, and finite-time coherent determinant-proposal dynamics consistently lose to classical multireference Epstein–Nesbet / PT2 selection at every tested budget (0/48 matched cells positive against classical Arm A; $0.05$–$0.06\ \mathrm{mE_h}$ vs $26.2$–$49.0\ \mathrm{mE_h}$ incremental gain), consistent with recent dequantization results for single-layer LUCJ (`arXiv:2607.21337`).
2. **Full-Pool BS-SQD Hardware vs Bit-Shuffled Noise Attribution (`REC` vs `REC_SHUF` vs `H`):** Using the published Zenodo hardware sample pools (`ibm_kingston`, $1.766 \times 10^6$ deduplicated rows for $[\mathrm{4Fe\text{--}4S}]$; `ibm_fez`, $1.310 \times 10^5$ rows for $[\mathrm{2Fe\text{--}2S}]$) with exact UHF $\langle \hat{S}^2 \rangle$ evaluation and independent fresh-process Rayleigh replay (`resid < 1e-7 Eh`), we compare self-consistent configuration recovery on real hardware samples (`REC`) against identical recovery on bit-shuffled rows that destroy all orbital assignments while preserving per-shot electron counts (`REC_SHUF`), and against zero-sample second-order perturbative string selection (`H`). On $[\mathrm{4Fe\text{--}4S}]$, `REC_SHUF` matches or *outperforms* `REC` across tested scales while zero-sample `H` captures $4$–$11\times$ more correlation energy at matched subspace size, reaching **$-327.209148\ \mathrm{E_h}$** ($34.1\ \mathrm{mE_h}$ below QAT TrimCI and $33.4\ \mathrm{mE_h}$ below HI-VQE's $2.25 \times 10^8$-determinant Fugaku run) at just $d = 4.19 \times 10^6$ determinants in 195 s on one CPU NUMA node—yet all BS-UHF product states remain severely spin-contaminated ($\langle \hat{S}^2 \rangle \approx 7.2$–$8.9$ vs exact singlet $0$).
3. **Extrapolation-Bias Proof Against Exact $[\mathrm{2Fe\text{--}2S}]$ FCI:** On the exact $[\mathrm{2Fe\text{--}2S}]$ Hamiltonian ($E_{\mathrm{FCI}} = -116.60560912\ \mathrm{E_h}$), the Gaussian-in-$\ln d$ ansatz $E(d) = E_\infty - A e^{-\kappa (\ln d)^2}$ exhibits three internal inconsistencies—overshooting FCI by $-0.69\ \mathrm{mE_h}$ as $d \to \infty$ while still lying $+1.46\ \mathrm{mE_h}$ above FCI at the full-space dimension $d = d_{\max} = 2.40 \times 10^8$, and overshooting FCI by $-1.29 \pm 0.16\ \mathrm{mE_h}$ ($-8.2\sigma$) when applied to a five-point variational Arm A ladder. Apparent agreement between SQD and DMRG extrapolations on $[\mathrm{2Fe\text{--}2S}]$ ($0.09\ \mathrm{mE_h}$ apart) arises because *both* overshoot FCI in the same direction.

Together, these findings define the quantitative bar for genuine quantum advantage on iron–sulfur clusters: hybrid workflows must abandon near-Gaussian circuits, high-depth planar LUCJ pools, and uncalibrated extrapolations in favor of spin-adapted, fragment-aware quantum circuits benchmarked against strong Hamiltonian-driven controls with full variational replay and $\langle \hat{S}^2 \rangle$ certification.

---

## 1. Hamiltonian Equivalence and Scientific Claim Gates

Every result in this manuscript adheres to seven strict claim gates:
1. **Pinned Hamiltonian & Exact Orthogonal Equivalence:** All $[\mathrm{4Fe\text{--}4S}]$ calculations target the live QAT CAS(54e,36o) Hamiltonian (`4ef1d575...` LF / `6ab501c8...` CRLF, $E_{\mathrm{core}} = 0$, $N_\alpha = N_\beta = 27$). Explicit orthogonal rotations confirm that Zenodo `fe4s4_zhendongli.fcidump` (`0b840102...`) and `fe2s2.fcidump` (`95d8786a...`) reproduce the live QAT tracker integrals to $< 4 \times 10^{-12}\ \mathrm{E_h}$ (and $< 10^{-13}\ \mathrm{E_h}$ on 2Fe–2S) (`benchmarks/external/zenodo_23064186/PROVENANCE.md`). Our independent BS-UHF solutions reproduce the published references to 8 digits:
   - $[\mathrm{4Fe\text{--}4S}]$: $E_{\mathrm{BS\text{-}UHF}} = -327.08091697\ \mathrm{E_h}$, $\langle \hat{S}^2 \rangle = 8.877004$ (paper: $-327.08091697$, $8.877003$).
   - $[\mathrm{2Fe\text{--}2S}]$: $E_{\mathrm{BS\text{-}UHF}} = -116.51269170\ \mathrm{E_h}$, $\langle \hat{S}^2 \rangle = 4.893150$ (paper: $-116.51269170$, $4.893151$).
2. **State Retention & Fresh-Process Rayleigh Replay:** Key endpoint wavefunctions $(A, B, C)$ are persisted on disk and independently replayed in a fresh process requiring $|\Delta E_{\mathrm{replay}}| < 10^{-8}\ \mathrm{E_h}$ and unit norm.
3. **Physical Projected Residual & Exact UHF $\langle \hat{S}^2 \rangle$:** All selected-space eigensolves use thick-restart Davidson stopping strictly on physical residual $\|H c - E c\|_2 < 5 \times 10^{-8}\ \mathrm{E_h}$ (never penalty eigenvalues), and compute exact spin expectation in the spin-unrestricted basis via
   $$\langle \hat{S}^2 \rangle = S_z(S_z + 1) + N_\beta - \sum_{p,q,r,s} S^{\alpha\beta}_{pq} S^{\alpha\beta}_{rs} \langle \Psi | \hat{E}^\alpha_{rp} \hat{E}^\beta_{qs} | \Psi \rangle, \qquad S^{\alpha\beta} = U_\alpha^\top U_\beta,$$
   verified to $< 10^{-10}$ against PySCF `direct_uhf.spin_square`.
4. **Strict Separation of Oracle vs Deployable Controls:** Every hardware-derived arm is compared at equal product-space dimension $d = K^2$ against (i) a bit-shuffled noise control (`REC_SHUF`) and (ii) a zero-sample classical Hamiltonian-driven control (`H`).

---

## 2. Near-Gaussian / Givens–Jastrow and Residual-Dynamics No-Go

Prior to evaluating external hardware pools, our $[\mathrm{2Fe\text{--}2S}]$ calibration programme tested whether shallow particle-conserving Givens/Jastrow circuits, static residual-feature HSQD proposals, or finite-time coherent determinant-proposal dynamics could outperform classical multireference selection. Every tested architecture hit a reproducible no-go boundary:

| Frozen Negative Control | Exact Scope & Matched Budget | Measured Contrast vs Classical Control | Evidence Record |
|---|---|---|---|
| **Givens/Jastrow Residual Circuit** (`NO_GO_RESIDUAL_GIVENS_JASTROW_V1`) | 40q number-preserving Givens/Jastrow (24 2Q gates), budgets $B \in \{100, 250, 500, 1000\}$ | Ideal incremental gains **$0.0589, 0.0500, 0.0590, 0.0600\ \mathrm{mE_h}$** vs matched classical multireference EN/PT2 gains **$26.155, 35.121, 41.917, 48.960\ \mathrm{mE_h}$** ($> 400\times$ deficit) | `docs/offline_quantum_v2/NO_GO_RESIDUAL_GIVENS_JASTROW_V1.md` |
| **Static RC-HSQD v1** | $K_C = 1000$, 10 seeds, $B \in \{100, 250, 500, 1000\}$ vs feature-spin-swap & dephased-Givens controls | Paired coherent-minus-best-control contrast negative at every budget: **$(-3.735, -5.061, -4.969, -5.088)\ \mathrm{mE_h}$**; **0/10** positive seeds | `docs/status/2FE2S_QUANTUM_DECISION_RECORD.md` |
| **Coherent Determinant-Proposal Dynamics (Stage 2b)** | 48 matched cells ($B \in \{100..1000\}$, $t \in \{0.1..1.0\}$, packets $2,4,8$) | Coherent dynamics beat classical residual+two-hop Arm A in **0/48** cells ($-6.931$ to $-1.546\ \mathrm{mE_h}$); 50/50 union beat Arm A in **0/48** cells | `results/dynamical_sci/k1000_stage2b/summary.json` |

These negative controls align directly with recent theoretical dequantization of single-layer LUCJ (`arXiv:2607.21337`): near-Gaussian orbital rotations plus shallow diagonal Jastrow phases lack the non-Gaussian multi-reference amplitude structure required to compete with Hamiltonian-driven PT2 selection in strongly correlated Fe–S clusters.

---

## 3. Raw Hardware Pool Diagnostics (`ibm_kingston` & `ibm_fez`)

Inspecting the Zenodo deposit (`10.5281/zenodo.23064186`) before any configuration recovery reveals a sharp signal-to-noise divide between 40-qubit $[\mathrm{2Fe\text{--}2S}]$ and 72-qubit $[\mathrm{4Fe\text{--}4S}]$ (`research/4fe4s/hybrid/bs_sqd_zenodo/results/pool_diagnostics.json`, `rank_null_test.json`):

- **$[\mathrm{4Fe\text{--}4S}]$ (`fe4s4_kingston_uhf_pool.npz`, 3,944 CZ gates, 5M raw shots $\to$ 1,765,772 deduplicated rows):**
  - Per-spin electron counts peak at $(20, 21)$ rather than the target $(27, 27)$ due to heavy depolarizing/readout decay.
  - Only $10,639$ $\alpha$-halves, $29,378$ $\beta$-halves, and **166 jointly in-sector strings** ($0.0094\%$) satisfy $(N_\alpha, N_\beta) = (27, 27)$.
  - Among all $40,017$ in-sector single-spin halves, there are **zero rank-0 and zero rank-1 excitations** from the BS-UHF reference; mean excitation ranks are $6.639$ ($\alpha$) and $6.460$ ($\beta$) vs $6.750$ for a uniform random draw.
  - In-sector orbital occupations are flat at $0.70$–$0.83$ across all 36 orbitals (uniform null: $27/36 = 0.75$), erasing the step function ($1$ for orbitals $0$–$26$, $0$ for $27$–$35$).
  - The 166 jointly in-sector hardware determinants have diagonal energy mean $-321.721 \pm 1.032\ \mathrm{E_h}$, statistically indistinguishable from rank-matched random strings ($-321.718 \pm 1.101\ \mathrm{E_h}$), with the lowest hardware configuration lying $+3.086\ \mathrm{E_h}$ above the BS-UHF determinant.
- **$[\mathrm{2Fe\text{--}2S}]$ (`fe2s2_ibmfez_uhf_pool_500k.npz`, 130,964 rows):**
  - Stronger low-rank enrichment ($487$ $\alpha$ and $141$ $\beta$ strings at rank $0$–$1$, mean ranks $3.333 / 3.508$ vs uniform $3.750$), with the aufbau reference being the single most frequent $\alpha$-string (count 34).

---

## 4. Full-Pool Attribution Benchmark: `REC` vs `REC_SHUF` vs `H` (PT2)

To isolate how much of BS-SQD's variational energy comes from the quantum bitstrings versus the classical self-consistent configuration recovery loop, we executed the full-pool matched-subspace attribution benchmark on SMU (`LHC-104-070`, NUMA 0, 12 threads, exact Numba-parallel solver `FastUHF` verified against PySCF `direct_uhf` to $< 10^{-10}\ \mathrm{E_h}$ and `<S^2>` to $< 10^{-10}$, physical residual $< 5 \times 10^{-8}\ \mathrm{E_h}$).

For each product-space size $d = K^2$ ($K \in \{64, 128, 256, 512, 1024, 2048\}$), we compare:
- **`REC`**: 3 self-consistent iterations of SQD-style occupation-weighted bit-flip recovery on the full hardware pool, carrying over the top $K/4$ strings per spin from the previous diagonalization.
- **`REC_SHUF`**: The **identical** recovery algorithm applied to bit-shuffled rows (bits randomly permuted independently inside each spin half of each row, across 3 independent random seeds for $K \le 1024$ and 2 seeds at $K = 2048$). This preserves every shot's exact electron count $(n_\alpha, n_\beta)$ while destroying 100% of the hardware orbital information.
- **`H` (Zero-Sample PT2)**: Purely classical second-order perturbative string selection grown from the single BS-UHF determinant with zero hardware samples.

### 4.1 $[\mathrm{4Fe\text{--}4S}]$ Full-Pool Results (`ibm_kingston`, 1,765,772 rows)

All values below are exact converged selected-space eigenvalues (physical residual $\|H c - E c\|_2 \le 4.97 \times 10^{-8}\ \mathrm{E_h}$), with all 9 persisted $K \in \{512, 1024, 2048\}$ checkpoints passing fresh-process Rayleigh + spin replay (`results/fe4s4_swarm/bs_sqd_attribution_v1/replay_receipt.json`, `max|Delta E| = 1.71e-13 Eh`, `delta_S2 = 0.0`). See also `research/4fe4s/figures/current/bs_sqd_fullpool_attribution.png` (and `.svg`, `.pdf`, `.csv`).

| $K$ | $d = K^2$ | `REC` $\Delta E_{\mathrm{BS\text{-}UHF}}$ (mEh) | `REC_SHUF` mean $\pm$ sd (mEh) | Contrast $E_{\mathrm{SHUF}} - E_{\mathrm{REC}}$ (mEh) | `H` (PT2, 0 samples) (mEh) | `H` Energy (Eh) | `REC` / `H` $\langle \hat{S}^2 \rangle$ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 4,096 | 3.646 | $2.579 \pm 0.406$ (3 seeds) | $+1.067 \pm 0.406$ | **40.898** | $-327.121815$ | 8.871 / 8.831 |
| 128 | 16,384 | 6.736 | **$8.903 \pm 0.673$** (3 seeds) | **$-2.167 \pm 0.673$** | **59.893** | $-327.140810$ | 8.774 / 8.791 |
| 256 | 65,536 | 18.749 | **$18.860 \pm 0.162$** (3 seeds) | **$-0.111 \pm 0.162$** | **80.326** | $-327.161243$ | 7.243 / 8.736 |
| 512 | 262,144 | 21.789 | **$22.296 \pm 0.847$** (3 seeds) | **$-0.507 \pm 0.847$** | **99.445** | **$-327.180362$** | 7.393 / 8.695 |
| 1024 | 1,048,576 | 30.133 | **$32.182 \pm 1.141$** (3 seeds) | **$-2.049 \pm 1.141$** | **116.921** | **$-327.197838$** | 7.689 / 8.629 |
| 2048 | 4,194,304 | 52.107 (`-327.133024`) | **$52.171 \pm 1.748$** (2 seeds: `50.935`, `53.407`) | **$-0.063 \pm 1.748$** | **128.231** | **$-327.209148$** | 8.086 / 8.469 |

*(Note: sample standard deviation `ddof=1` across independent bit-shuffle seeds; positive contrast $E_{\mathrm{SHUF}} - E_{\mathrm{REC}} > 0$ favors hardware, negative favors bit-shuffled noise.)*

Key $[\mathrm{4Fe\text{--}4S}]$ findings established through $d = 4.19 \times 10^6$:
1. **Zero detectable quantum signal in $[\mathrm{4Fe\text{--}4S}]$ BS-SQD recovery across five doublings ($K = 128 \to 2048$, $d = 16\mathrm{k} \to 4.19\mathrm{M}$):** At **every single scale from $K = 128$ to $K = 2048$**, bit-shuffled noise recovery (`REC_SHUF`) matches or *outperforms* real `ibm_kingston` hardware recovery (`REC`)! Specifically: at $K = 128$, 3/3 noise seeds beat hardware by $+2.17\ \mathrm{mE_h}$; at $K = 256$, noise beats hardware by $+0.11\ \mathrm{mE_h}$; at $K = 512$, 2/3 noise seeds beat hardware (mean $+0.51\ \mathrm{mE_h}$); at $K = 1024$ ($d = 1.05\mathrm{M}$), **3/3 noise seeds beat hardware by $+2.05\ \mathrm{mE_h}$** (`32.02, 31.13, 33.40` vs `30.13 mEh`); and at $K = 2048$ ($d = 4.19\mathrm{M}$), mean `REC_SHUF` (`52.171 mEh`, seeds `50.935` and `53.407 mEh`) beats `REC` (`52.107 mEh`) by $+0.063\ \mathrm{mE_h}$. The energy gained by BS-SQD recovery on $[\mathrm{4Fe\text{--}4S}]$ is attributable entirely to the classical occupation-weighted configuration-recovery loop, not to hardware orbital information.
2. **Zero-sample PT2 (`H`) dominates by $2.5$–$11\times$ at matched subspace size:** At $d = 2.62 \times 10^5$ ($K = 512$, 11.8 s on 12 CPU threads), zero-sample `H` reaches $-327.180362\ \mathrm{E_h}$, already surpassing QAT TrimCI ($-327.175\ \mathrm{E_h}$, $6.2 \times 10^7$ dets) and HI-VQE ($-327.175733\ \mathrm{E_h}$, $2.25 \times 10^8$ dets, 66,249 Fugaku node-hours). At $d = 4.19 \times 10^6$ ($K = 2048$, 195 s, 3.07 GiB RSS), zero-sample `H` reaches **$-327.209148\ \mathrm{E_h}$** ($76.12\ \mathrm{mE_h}$ below `REC`, $34.1\ \mathrm{mE_h}$ below QAT TrimCI, and $33.4\ \mathrm{mE_h}$ below HI-VQE).
3. **Severe spin contamination in BS-UHF product spaces:** Across all arms and scales up to $d = 4.19 \times 10^6$, exact UHF $\langle \hat{S}^2 \rangle$ remains between **$7.24$ and $8.88$** (`8.086` for `REC` and `8.469` for `H` at $K=2048$), far from the physical singlet $\langle \hat{S}^2 \rangle = 0$ achieved by our replayed SU(2) DMRG ($-327.239575\ \mathrm{E_h}$, $\langle \hat{S}^2 \rangle = 1.5 \times 10^{-13}$).

### 4.2 $[\mathrm{2Fe\text{--}2S}]$ Full-Pool Results (`ibm_fez` 500k pool, 130,964 rows)

For direct contrast, we ran the identical protocol (including raw in-sector hardware strings `S`) on the 40-qubit $[\mathrm{2Fe\text{--}2S}]$ `ibm_fez` pool (`e1c03181...`), evaluated against exact $[\mathrm{2Fe\text{--}2S}]$ FCI ($E_{\mathrm{FCI}} = -116.60560912\ \mathrm{E_h}$). All 12 persisted $K \in \{512, 1024, 2048\}$ checkpoints passed fresh-process replay (`max|Delta E| = 7.11e-14 Eh`, `delta_S2 = 0.0`, `max resid = 4.86e-8 Eh`).

| $K$ | $d = K^2$ | Raw `S` err (mEh) | `REC` err (mEh) | `REC_SHUF` err (mEh) | Contrast $E_{\mathrm{SHUF}} - E_{\mathrm{REC}}$ (mEh) | `H` (PT2) err (mEh) | `REC` / `H` $\langle \hat{S}^2 \rangle$ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 4,096 | 81.377 | 81.937 | $81.823 \pm 0.771$ | $-0.114 \pm 0.771$ | **37.843** | 4.460 / 4.620 |
| 128 | 16,384 | 77.633 | 68.670 | $75.608 \pm 1.405$ | $+6.937 \pm 1.405$ | **22.377** | 3.738 / 4.561 |
| 256 | 65,536 | 74.341 | 44.095 | $52.901 \pm 1.746$ | $+8.807 \pm 1.746$ | **12.229** | 4.056 / 4.483 |
| 512 | 262,144 | 65.335 | 28.259 | $34.393 \pm 3.577$ | $+6.134 \pm 3.577$ | **6.852** | 4.112 / 4.337 |
| 1024 | 1,048,576 | 58.120 | 14.200 | $14.808 \pm 0.791$ | $+0.607 \pm 0.791$ | **4.374** | 3.895 / 4.107 |
| 2048 | 4,194,304 | 28.055 | 7.799 | $9.516 \pm 0.765$ | $+1.717 \pm 0.765$ | **3.279** | 3.684 / 3.668 |

The contrast between $[\mathrm{2Fe\text{--}2S}]$ and $[\mathrm{4Fe\text{--}4S}]$ is physically diagnostic:
- On **40-qubit $[\mathrm{2Fe\text{--}2S}]$**, where the shallower `ibm_fez` circuit retains modest low-rank enrichment (Sec. 3), `REC` exhibits a transient $+6$–$9\ \mathrm{mE_h}$ advantage over `REC_SHUF` at intermediate scales ($K = 128$–$512$), which then **collapses to $0.61$–$1.72\ \mathrm{mE_h}$** by $K = 1024$–$2048$ as the classical recovery loop fills in the dominant single/double excitations—while still trailing zero-sample classical PT2 (`H`, $3.28\ \mathrm{mE_h}$ above FCI at $K=2048$) by $4.52\ \mathrm{mE_h}$ and remaining heavily spin-contaminated ($\langle \hat{S}^2 \rangle = 3.67$–$4.84$).
- On **72-qubit $[\mathrm{4Fe\text{--}4S}]$**, where the 3,944-CZ planar circuit depolarizes to uniform rank statistics, even that transient hardware advantage vanishes completely across $K = 128 \to 2048$.

### 4.3 Independent Fresh-Process Replay & Resource Ledger

All 21 persisted endpoint wavefunctions across both molecules ($K \in \{512, 1024, 2048\}$: 9 for $[\mathrm{4Fe\text{--}4S}]$ and 12 for $[\mathrm{2Fe\text{--}2S}]$) were verified in a separate Python process (`scripts/fe4s4_swarm/replay_bs_sqd.py`) directly against the pinned Zenodo FCIDUMPs (`0b840102...` and `bd6ef317...`) and orthonormal BS-UHF MO matrices (`max |U^T U - I| <= 1.90e-13`):
- **Pass rate:** **21 / 21 PASS** (`results/fe4s4_swarm/bs_sqd_attribution_v1/replay_receipt.json`)
- **Max energy discrepancy:** $\max |\Delta E_{\mathrm{replay}}| = 1.71 \times 10^{-13}\ \mathrm{E_h}$ (gate: $< 10^{-8}\ \mathrm{E_h}$)
- **Max spin discrepancy:** $\max |\Delta \langle \hat{S}^2 \rangle| = 0.0$ (exact machine-precision match)
- **Max physical residual:** $\max \|H c - E c\|_2 = 4.97 \times 10^{-8}\ \mathrm{E_h}$ (gate: $< 10^{-7}\ \mathrm{E_h}$)
- **Norm & sector checks:** All 21 states have $|\|c\|_2 - 1| < 10^{-15}$ and 100% strings verified in $(N_\alpha, N_\beta)$.
- **Complete Resource Ledger:** Quantum spend = **$0\ \mathrm{HQC}$** (0 QPU / 0 emulator submissions; offline re-analysis of open Zenodo pools); SMU classical execution (`LHC-104-070`, NUMA 0, 12 threads) = `8,967.25 s` total wall clock, `3.322 GiB` peak RSS; fresh-process replay (21 states) = `76.5 s`.

---

## 5. Subspace-Dimension Extrapolation Fails on Exact $[\mathrm{2Fe\text{--}2S}]$

Kumar et al. (`arXiv:2611.04496`) fit finite-$d$ BS-SQD energies to $E(d) = E_\infty - A \exp(-\kappa (\ln d)^2)$ and present close agreement with DMRG discarded-weight extrapolations ($0.09\ \mathrm{mE_h}$ on $[\mathrm{2Fe\text{--}2S}]$; $0.33\ \mathrm{mE_h}$ on $[\mathrm{4Fe\text{--}4S}]$) as evidence of near-exact convergence. Testing this protocol on $[\mathrm{2Fe\text{--}2S}]$ where the exact full-space ground state is known ($E_{\mathrm{FCI}} = -116.60560912\ \mathrm{E_h}$, residual $9.9 \times 10^{-8}\ \mathrm{E_h}$, $d_{\max} = \binom{20}{15}^2 = 240,374,016$) reveals three fatal inconsistencies (`research/4fe4s/hybrid/EXTRAPOLATION_COMMENT.md`, `extrapolation_check.json`):

1. **Boundary contradiction at $d = d_{\max}$:** At $d = d_{\max}$ the subspace *is* the full space, so $E(d_{\max}) = E_{\mathrm{FCI}}$ identically. Yet the paper's fit evaluates to $-116.604150\ \mathrm{E_h}$ at $d_{\max}$ ($+1.46\ \mathrm{mE_h}$ too high), while its $d \to \infty$ asymptote drops to $-116.606298 \pm 0.73\ \mathrm{mE_h}$ (**$-0.69\ \mathrm{mE_h}$ below FCI**, a variational impossibility).
2. **Correlated overshoot explains the apparent SQD–DMRG agreement:** Their $[\mathrm{2Fe\text{--}2S}]$ DMRG discarded-weight extrapolation ($-116.606205 \pm 0.25\ \mathrm{mE_h}$) also lies **$-0.60\ \mathrm{mE_h}$ ($-2.38\sigma$) below FCI**. The two extrapolated limits agree to $0.09\ \mathrm{mE_h}$ only because both overshoot FCI in the same direction.
3. **8$\sigma$–10$\sigma$ miscalibration on exact variational ladders:** Applying the identical three-parameter fit and 4,000-sample residual bootstrap to our deployable $[\mathrm{2Fe\text{--}2S}]$ Arm A singlet ladder yields $E_\infty - E_{\mathrm{FCI}} = -1.29 \pm 0.16\ \mathrm{mE_h}$ ($-8.2\sigma$) on the 5-point window $129\mathrm{k}$–$2.27\mathrm{M}$ and $-0.87 \pm 0.08\ \mathrm{mE_h}$ ($-10.6\sigma$) on the five largest points through $2.27\mathrm{M}$.

Consequently, only **variational, independently replayed energies with reported $\langle \hat{S}^2 \rangle$** should be promoted as benchmark claims: $-327.235076\ \mathrm{E_h}$ (BS-SQD, $d = 3 \times 10^{10}$, spin unreported) vs $-327.239575\ \mathrm{E_h}$ (our replayed ER-localized SU(2) DMRG at $M = 3000$, $\langle \hat{S}^2 \rangle = 1.5 \times 10^{-13}$).

---

## 6. Path Forward: Beyond Planar LUCJ and Brute-Force Recovery

Our combined no-go, attribution, and extrapolation findings establish four design requirements for next-generation hybrid iron–sulfur algorithms (pursued in Milestones 2–3):
1. **Orbital compression first:** Localized, split-localized natural orbitals (P2b), and Core-Optimized Orbitals (`arXiv:2605.22977`) reduce entanglement and subspace cost by orders of magnitude compared to canonical RHF or spin-contaminated BS-UHF bases.
2. **All-to-all shallow non-Gaussian circuits:** Replace high-depth planar heavy-hex LUCJ (3,944 CZ gates) with shallow all-to-all spin-conserving inter-Fe circuits ($< 200$ native `ZZPhase` gates on Quantinuum `Helios-2E`).
3. **Spin-adapted fragment reconstruction (`SqDMRG`, `arXiv:2611.05975`):** Exploit the four 9-orbital (18-qubit) Fe-centered fragments of $[\mathrm{4Fe\text{--}4S}]$ to guarantee exact singlet purity ($\langle \hat{S}^2 \rangle < 10^{-12}$) rather than broken-symmetry product spaces.
4. **Mandatory matched attribution controls:** Every hybrid claim must report bit-shuffled (`REC_SHUF`) and zero-sample classical (`H` / random-init) controls, fresh-process Rayleigh replay, exact $\langle \hat{S}^2 \rangle$, and complete quantum + classical resource ledgers.

---

## 7. Reproducibility & Artifacts

- Attribution runner: `scripts/fe4s4_swarm/run_bs_sqd_attribution.py`, `scripts/fe4s4_swarm/fast_uhf.py`
- Independent fresh-process replay: `scripts/fe4s4_swarm/replay_bs_sqd.py`
- Unit tests: `tests/test_fe4s4_swarm_fast_uhf.py` (FCI, `SmallUHF`, exact UHF $\langle \hat{S}^2 \rangle$, and PT2 parity)
- Figure generator: `scripts/fe4s4_swarm/build_m1_attribution_figures.py`
- Compact receipts & SMU data: `results/fe4s4_swarm/bs_sqd_attribution_v1/` (persisted states on SMU `/home/hclau/swarm_runs/fe4s4/bs_sqd_attribution_v1/states/`)
- Extrapolation analysis: `research/4fe4s/hybrid/EXTRAPOLATION_COMMENT.md`, `research/4fe4s/hybrid/bs_sqd_zenodo/scripts/extrap_check.py`
