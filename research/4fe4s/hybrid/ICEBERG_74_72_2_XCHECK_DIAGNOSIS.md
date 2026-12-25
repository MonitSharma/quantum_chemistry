# `[[74,72,2]]` Iceberg Code `Helios-1E` X-Check Loss Diagnosis & Break-Even Analysis

**Date:** 2026-12-25  
**Scope:** Task 4 (`fe4s4_spsci`) — Diagnosis of systematic X-stabilizer rejection in `[[74,72,2]]` (Iceberg) encoded `[4Fe-4S]` 72q SPSCI on Quantinuum `Helios-1E` (noisy emulator; **0 real `Helios-1` HQC spent**).  
**Key Artifacts:**
- Script: [encoded_diag.py](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/scripts/fe4s4_swarm/spsci/encoded_diag.py), [encoded_breakeven.py](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/scripts/fe4s4_swarm/spsci/encoded_breakeven.py)
- Raw & parsed receipts: [results/fe4s4_swarm/spsci_v2/encoded_diag/](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/fe4s4_swarm/spsci_v2/encoded_diag/)
- Prior Dec 24 baselines: `results/fe4s4_swarm/spsci_v1/{enc_1E_50,enc_echo_1E_50,enc_echo_1E_ideal20}.json`

---

## 1. Executive Verdict

We isolated **two independent mechanisms** behind the collapse of `[[74,72,2]]` usable yield on `Helios-1E` (12–14% usable vs 76.8% valid on bare `Helios-1` hardware):

1. **Systematic X-check inversion (`P(X | ghz, cat, Z, num) = 13/52 = 0.250`, binomial two-sided `p = 0.00041` vs 0.50) is driven by `coherent_dephasing`.**
   - Under purely incoherent stochastic Pauli-Z errors, `P(X=+1) = (1 + (1-2p)^n)/2 >= 0.50` **always**; pushing `P(X=+1)` strictly below `0.50` requires a coherent phase shift across the 74-qubit GHZ superposition `(|0..0> + e^{i Phi} |1..1>)/sqrt(2)`.
   - Toggling **only** `coherent_dephasing=False` via `HeliosCustomErrorModel` on `Helios-1E` (`smoke_no_coh`, 20 shots, 0 chemistry gates, job `ae85e591-0117-469c-bbd5-df1d15ea3964`, `16.184 HQC`, **noisy emulator**) restored:
     - **`passed_X`**: `14/50 (28.0%)` → **`16/20 (80.0%)`** (Fisher's exact `p = 0.000115` vs `enc_1E_50`, `p = 0.000286` vs combined 100 shots).
     - **`P(X | ghz, cat, Z, num)`**: `6/26 (23.1%)` (bare) / `7/26 (26.9%)` (echo) → **`7/9 (77.8%)`** (Fisher's exact `p = 0.0060` vs bare, `p = 0.0040` vs combined `13/52`).
     - **`accepted_right_number` (usable yield)**: `6/50 (12.0%)` → **`7/20 (35.0%)`** (Fisher's exact `p = 0.040`).
     - Error-correlation sanity check: with `coherent_dephasing=False`, `median Hamming dist from |ref>` is **`0.5`** for `X=1` vs **`9.0`** for `X=0` (and `0.0` for all 7 usable shots), proving X-check failures now track real bit-flip/GHZ faults rather than uniform drift.
   - **Important confound disclosed honestly:** `smoke_no_coh` also used `n_gates = 0` (`158` 2Q gates, `depth_2q = 48`) instead of `n_gates = 94` (`346` 2Q gates, `depth_2q = 65`), because the remaining swarm org HQC credit pool entered a freeze (`code 1002` at `max_cost=150`). See §5 for the minimal 2-job (`~44 HQC`) follow-up quoted on `Helios-1SC` that cleanly separates `coherent_dephasing` from `n_gates = 0 -> 94`.

2. **Encoding/readout depth (`depth_2q = 48`, `158` 2Q gates) alone causes ~50% Z/number-conservation loss before any chemistry gate runs.**
   - Even with `n_gates = 0` and `coherent_dephasing = False`, `smoke_no_coh` gave `passed_Z = 12/20 (60%)`, `passed_ghz = 14/20 (70%)`, `right_number = 10/20 (50%)`.
   - The linear-chain center-outward GHZ preparation (arm length 36, `depth_2q ≈ 37`) plus 8-ancilla cat X-stabilizer readout (`depth_2q ≈ 10`) accounts for **74% of the full encoded circuit's 2Q depth (`48 / 65`)** and is already **2.2× deeper than the entire bare chemistry circuit (`depth_2q = 22`)**.
   - Adding the two `flip_all()` X-echoes only around the `depth_2q = 17` logic block (`enc_echo_1E_50`) left the `depth_2q = 48` prep/readout idle windows un-echoed, explaining why `echo=True` produced no statistically significant improvement (`P(X|gczn)`: `7/26` vs `6/26`, Fisher's exact `p = 1.00`).

---

## 2. Empirical `Helios-1E` Summary Table (All Noisy Emulator Except `NoErrorModel`)

| Run / Tag | Device / Error Model | `n_gates` / `n_2q` / `d_2q` | Shots | `ghz` | `cat` | `X` | `Z` | `P(X\|gczn)` | `num (27,27)` | Usable (`all&num`) | Cost (HQC) | Nexus Job ID |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `enc_echo_1E_ideal20` (Dec 24) | `Helios-1E` (`NoErrorModel`) | 94 / 346 / 65 | 20 | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 (100%) | 20/20 | **20/20 (100%)** | 27.112 | `de70c574-9516-48f0-a305-469dc7a3b042` |
| `enc_1E_50` (Dec 24) | `Helios-1E` (`QSystemErrorModel`, `no_echo`) | 94 / 346 / 65 | 50 | 44/50 | 50/50 | 14/50 | 36/50 | 6/26 (23.1%) | 27/50 | **6/50 (12.0%)** | 59.280 | `1c710184-4e44-45d8-a6ce-01431f788711` |
| `enc_echo_1E_50` (Dec 24) | `Helios-1E` (`QSystemErrorModel`, `echo`) | 94 / 346 / 65 | 50 | 38/50 | 50/50 | 20/50 | 37/50 | 7/26 (26.9%) | 27/50 | **7/50 (14.0%)** | 60.280 | `5c391cd3-847d-404f-a7b6-4948a695a85d` |
| `smoke_no_coh` (Dec 25) | `Helios-1E` (`HeliosCustomErrorModel`, `coherent_dephasing=False`, `no_echo`) | 0 / 158 / 48 | 20 | 14/20 | 20/20 | **16/20** | 12/20 | **7/9 (77.8%)** | 10/20 | **7/20 (35.0%)** | 16.184 | `ae85e591-0117-469c-bbd5-df1d15ea3964` |

Strict chunk-0 duplicate check (`nexus_encoded.parse`):
- `enc_1E_50`: chunks `[32, 18]`, 1 repeated shot-0 dropped → 50 shots.
- `enc_echo_1E_50`: chunks `[32, 18]`, 1 repeated shot-0 dropped → 50 shots.
- `enc_echo_1E_ideal20`: chunks `[20]`, 0 dropped → 20 shots.
- `smoke_no_coh`: chunks `[20]`, 0 dropped → 20 shots (`raw_sha256 = 222acefd1c65243fd62b470f25606b5991f8ed6ed075a68723e4fe38bd5b97a2`).

All 8 attempted Wave-1 `QSystemErrorModel` runs (`g0_noecho_100`, `g0_phi{90,180,270}_100`, `g0_xcat_100`, `g47_noecho_100`, `g94_noecho_200`, `g94_echo_200`) failed before execution with `code 1002: Job max-cost exceeds available credits` (**0 HQC consumed**).

---

## 3. Inferred Coherent Phase Drift Angle

Under `P(X=+1) = (1 + V cos(Phi_coh)) / 2`, matching the observed `13/52 = 0.250` on default `QSystemErrorModel` implies a collective 74-qubit GHZ phase shift of:

| Incoherent Visibility `V` | Implied `Phi_coh` (rad) | `Phi_coh / pi` | Per-qubit total (`mrad`) | Per-qubit per 2Q layer (`mrad`) |
|---:|---:|---:|---:|---:|
| 1.0 | 2.094 | 0.667 | 28.3 | 0.435 |
| 0.9 | 2.160 | 0.687 | 29.2 | 0.449 |
| 0.8 | 2.246 | 0.715 | 30.4 | 0.467 |
| 0.7 | 2.366 | 0.753 | 32.0 | 0.492 |
| 0.6 | 2.556 | 0.814 | 34.5 | 0.531 |

This is completely consistent with trapped-ion linear/transport coherent dephasing of **~0.44–0.53 mrad per qubit per 2Q layer**, which is harmless on bare single-qubit `Z`-basis readout (`depth_2q=22`) but adds constructively across `N = 74` qubits in a global GHZ superposition to invert the X-stabilizer parity.

---

## 4. Analytic + Monte-Carlo Break-Even Model (`encoded_breakeven.py`)

Measured/quoted cost constants (Dec 24, 2026):
- **Bare 72q SPSCI:** `72` qubits, `188` 2Q gates, `depth_2q = 22`, **`0.6744 HQC/shot`** (`337.20 / 500`), measured valid `384/500 = 76.8%` → **`0.878 HQC/usable shot`**.
- **Encoded `[[74,72,2]]` (Iceberg):** `84` qubits, `346` 2Q gates, `depth_2q = 65`, **`1.096 HQC/shot`** (`Helios-1SC` quote `548 / 500 = 1.625×` bare).

**Fundamental raw HQC break-even bound:**
$$\frac{\text{HQC}_{\text{enc}}}{P_{\text{acc,enc}}} \le \frac{\text{HQC}_{\text{bare}}}{P_{\text{valid,bare}}} \iff P_{\text{acc,enc}} \ge 1.625\, P_{\text{valid,bare}}.$$
For our measured `P_valid,bare = 0.768`, this requires **`P_acc,enc >= 1.248 > 1.0` — algebraically impossible** at the current `1.625×` circuit HQC overhead (raw usable-shot cost break-even only becomes possible when `P_valid,bare < 1/1.625 = 61.5%`, i.e. deeper circuits where bare 72q collapses).

**Monte-Carlo stabilizer/Pauli-frame regimes (`N_mc = 50,000`, `p_meas = 2e-3`, `p_init = 1e-3`, `Phi_coh = 0` unless noted):**

| Regime | `p2` (2Q fid) | `gamma_mem` | `Phi_coh` | `P(X)` | `P(Z)` | Usable (`all&num`) | Clean | Corrupt\|Usable | HQC/usable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Near-term `Helios-1E` (`coh=0`) | `1.5e-3` (99.85%) | `2.5e-4` | 0.0 | 0.527 | 0.696 | 31.4% | 13.2% | 57.9% | 3.49 |
| Near-term `Helios-1E` (`coh=2.1`) | `1.5e-3` (99.85%) | `2.5e-4` | 2.1 | 0.487 | 0.696 | 28.7% | 3.3% | 88.7% | 3.81 |
| Improved 2Q (`1e-3`) | `1.0e-3` (99.90%) | `1.0e-4` | 0.0 | 0.629 | 0.729 | 41.1% | 32.7% | 20.5% | 2.67 |
| Improved 2Q (`5e-4`) | `5.0e-4` (99.95%) | `3.0e-5` | 0.0 | 0.802 | 0.772 | 57.8% | 55.8% | 3.5% | 1.89 |
| FTQC bridge (`2e-4`) | `2.0e-4` (99.98%) | `1.0e-5` | 0.0 | 0.909 | 0.800 | 69.5% | 69.0% | 0.7% | 1.58 |
| High-fidelity (`1e-4`) | `1.0e-4` (99.99%) | `5.0e-6` | 0.0 | 0.945 | 0.809 | 73.6% | 73.4% | 0.3% | 1.49 |

*(Note: in `[[74,72,2]]` without fault-tolerant chemistry-gate gadgets, single 2Q-gate `XX`/`YY` faults inside the 188 chemistry gates remain undetectable weight-2 logical errors, so error-detection strictly improves SPAM/prep/idle purity rather than 2Q chemistry-gate faults.)*

Analytic zero-coherent-drift threshold (at `gamma_mem = p2 / 10`, `p_meas = 2e-3`, `p_init = 1e-3`):
- `P_acc >= 50%` requires **2Q fidelity `>= 99.947%`** (`p2 <= 5.33e-4`, `2.19 HQC/acc`).
- `P_acc >= 70%` requires **2Q fidelity `>= 99.987%`** (`p2 <= 1.27e-4`, `1.57 HQC/acc`).
- `P_acc >= 85%` and `90%` hit the `p2 = 1e-6` search bound in `breakeven_model.json` because at fixed SPAM (`p_meas = 2e-3, p_init = 1e-3` across 84 qubits) acceptance saturates at `~77.7%`; reaching `>= 85%` additionally requires lower SPAM (`p_meas + p_init < ~1.5e-3`).

---

## 5. Free `Helios-1SC` Quotes for Minimal Closing Experiment (When Credits Return)

Completed free `Helios-1SC` quotes (0 HQC):
- `quote_g0_50` (`0` gates, 50 shots, `158` 2Q, `d_2q = 48`): **`34.0 HQC`** (`ff25aa15-8088-413b-a6bc-eade8c29f8d7`)
- `quote_g0_20` (`0` gates, 20 shots, `158` 2Q, `d_2q = 48`): **`17.0 HQC`** (`c9ae6da4-b9ca-4ab7-8cab-72b4dd804ee4`)
- `quote_g47_20` (`47` gates, 20 shots, `252` 2Q, `d_2q = 56`): **`22.0 HQC`** (`8330ccde-38d9-41d6-b8e7-041d39bbac7c`)

**Minimal 2-job follow-up (~44 HQC total, `Helios-1E` only):**
1. `g0_default_coh_20` (`n_gates=0`, default `QSystemErrorModel`, 20 shots, `17.0 HQC`): proves `P(X)` drops below 0.50 with 0 chemistry gates, isolating `coherent_dephasing` from `n_gates`.
2. `g94_no_coh_20` (`n_gates=94`, `coherent_dephasing=False`, 20 shots, `~27.1 HQC`): proves turning off `coherent_dephasing` rescues the full 346-gate circuit.

**Recommended architectural redesign (not for current hardware):**
1. Replace the linear-chain GHZ prep (`depth_2q = 37`) with a **log-depth binary-tree GHZ** (`depth_2q = ceil(log2(74)) = 7`, cutting prep/idle coherent phase accumulation by **~5×**).
2. Add **XY4 / X dynamical decoupling** across all prep and readout idle intervals (not only around the 17-layer logic block).
3. **Verdict:** Bare 72q SPSCI remains strictly superior for `[4Fe-4S]` (`0.878 HQC/usable`, 100% of measured valid shots inside ideal support, occupation correlation `0.999` on Dec 24 `Helios-1`). Do **not** spend real `Helios-1` HQC on the current `[[74,72,2]]` circuit.

---

## 6. 0-Cloud Local Factorial Dephasing MC (`n_gates=0` vs `94`)

*Strictly labeled as **local hardware-calibrated stabilizer MC simulation** (`N = 100,000` shots/case, `p2 = 1.5e-3`, `gamma_mem = 1.2e-4`, `theta_coh = 0.50 mrad/qubit/layer`, `p_meas = 2e-3`, `p_init = 1e-3`) — **NOT** `Helios-1E`, **NOT** `SelenePlus`, and **NOT** real `Helios-1`. Artifact: [local_dephasing_ablation_mc.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/fe4s4_swarm/spsci_v2/encoded_diag/local_dephasing_ablation_mc.json).*

| Case | `n_gates` | `depth_2q` (echoed) | `coherent_dephasing` | `Phi_coh` (rad) | `P(X)` | `P(X\|gczn)` | `P(Z)` | Usable |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `g0_noecho_coh_OFF` | 0 | 48 (0) | OFF | 0.00 | 0.662 | **0.662** | 0.768 | 0.466 |
| `g0_noecho_coh_ON` | 0 | 48 (0) | ON | 1.78 | 0.466 | **0.465** | 0.767 | 0.327 |
| `g47_noecho_coh_OFF` | 47 | 56 (0) | OFF | 0.00 | 0.620 | 0.621 | 0.732 | 0.403 |
| `g47_noecho_coh_ON` | 47 | 56 (0) | ON | 2.07 | 0.443 | 0.445 | 0.729 | 0.288 |
| `g94_noecho_coh_OFF` | 94 | 65 (0) | OFF | 0.00 | 0.587 | **0.587** | 0.702 | 0.351 |
| `g94_noecho_coh_ON` | 94 | 65 (0) | ON | 2.41 | 0.435 | **0.436** | 0.701 | 0.260 |
| `g94_echo_coh_ON` | 94 | 65 (17) | ON | 1.78 | 0.482 | **0.482** | 0.697 | 0.286 |
| `treeGHZ_g94_fullDD_coh_ON` | 94 | 34 (30) | ON | 0.15 | 0.650 | **0.650** | 0.698 | **0.386** |

**Factorial attribution (`P(X|gczn)`):**
- Turning `coherent_dephasing` OFF → ON drops `P(X|gczn)` by **`-19.7 pp`** at `n_gates=0` and **`-15.1 pp`** at `n_gates=94` (crossing strictly below `0.50` in both cases).
- Increasing `n_gates` `0 → 94` with `coherent_dephasing=OFF` drops `P(X|gczn)` by only **`-7.5 pp`** (`0.662 → 0.587`, staying well above `0.50`).
- Logic-only `echo=True` (`depth_echoed = 17` of `65`) recovers only **`+4.6 pp`** (`0.436 → 0.482`), consistent with `enc_echo_1E_50` failing to eliminate X-check rejection.
- Binary-tree GHZ + full DD (`depth_2q = 34`, `depth_echoed = 30`) recovers **`+21.4 pp`** (`0.436 → 0.650`) and lifts usable yield from `0.260 → 0.386`.
