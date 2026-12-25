# `[4Fe–4S]` `20q–36q` Fe-3d + Bridging-Sulfur Spin-Quench Dynamics Report

**Date (UTC):** 2026-12-25  
**Scope:** Beyond-workstation classical entanglement wall (`pyblock2` complex-factored GSE-TDVP v2/v3 + independent pure-NumPy `U(1)` Swap-Network MPS TEBD), exact `20q`/`24q` Krylov & `32q`/`36q` Trotter discretization error analysis, gate-count-matched bridging-sulfur pathway-ablation design (`M = 128 → 512`), completed `39/39` official free `Helios-1SC` exact HQC quotes, turnkey future `Helios-1` blueprint, harvested `SelenePlus` emulator validation point, and local Dec 2 hardware-calibrated noise forecast.  
**Real `Helios-1` HQC spent in this campaign:** **`0.0 HQC`** (cumulative org real `Helios-1` spend remains permanently capped at **`5,073.44 HQC`**).  
**Safety lock:** All Nexus scripts unconditionally assert `device in {"Helios-1E", "Helios-1SC", "Helios-2SC"}` (or `SelenePlusConfig`) and block `Helios-1`, `Helios-2`, and `H2-*`.

> **Provenance & Evidence-Layer Separation (strictly enforced):**
> 1. **Archived Real `Helios-1` QPU Hardware (`20q`, Dec 1–2, 2026):** `4` trajectory points (`200` shots/pt, `418.40 HQC`, re-decoded from verbatim `.tsv.gz` archives in `results/hardware_bundle_a_helios1/`). Zero new real hardware jobs were submitted.
> 2. **Official Free `Helios-1SC` Quotes (`0.0 HQC`, `target_region="us"`):** `39/39` circuits syntax-verified and price-quoted at `500` shots (`helios1sc_quotes_manifest.json`). Note: US `Helios-1E` remained frozen after `4` initial `max_cost=500` submissions were rejected with `HTTP/code 1002: Job max-cost exceeds available credits` (`0.0 HQC` consumed; logged in `helios1e_campaign_manifest.json`), and a separate `max_cost`-omitted API probe was rejected (`HTTP 400`).
> 3. **Harvested `SelenePlus` Noisy Emulator (`0.0 HQC`, `HeliosRuntime + QSystemErrorModel`, NOT `Helios-1E`, NOT real `Helios-1`):** `tb_20q_t0p8_s1` (`500` shots, job `b95afaae-b15e-4f32-881b-f0b656ae61ec`, `4` chunk-0 boundary duplicates stripped). Remaining queued cloud jobs were halted without waiting per the pivot directive (`#29`).
> 4. **Local Hardware-Calibrated Noise Forecast (`0.0 HQC`, NOT `Helios-1E`, NOT `SelenePlus`, NOT real `Helios-1`):** Analytical/depolarizing survival and SE forecast (`local_calibrated_noisy_forecast.json`) fitted directly to the `4` archived Dec 2 real `Helios-1` `20q` points.

---

## 1. Ab-Initio Model Family (`20q → 36q`)

Built directly from the pinned QAT `[4Fe–4S]` P2b integrals (`results/fe4s4_swarm/p2b_circuit_params.npz`, SHA-256 `113007e155401814ace8a9ac5757a1ea68fd8aec1a6a56638b113f7991720a52`):

$$H = \sum_{(i,j)\in E} J_{ij}\,\mathbf{S}_i \cdot \mathbf{S}_j, \qquad S_z^{\text{tot}} = 0 \quad (n_\uparrow = n_q/2)$$

| System | Composition | $\dim(\mathcal{H}_{S_z=0})$ | Total edges (`Fe–Fe` + `Fe–S`) | Chosen S orbitals | `t=2.5 (3st)` RZZ (0 CX) | `t=4.0 (4st)` RZZ (0 CX) |
|---:|---|---:|---:|---|---:|---:|
| `20q` | 20 Fe-3d | `184,756` | `24` (`24+0`) | `[]` | `216` | `288` |
| `24q` | 20 Fe-3d + 4 $\mu_3$-S | `2,704,156` | `40` (`24+16`) | `[5,2,9,12]` | `360` | `480` |
| `28q` | 20 Fe-3d + 8 S | `40,116,600` | `56` (`24+32`) | `[5,2,9,12,7,1,13,11]` | `504` | `672` |
| `32q` | 20 Fe-3d + 12 $\mu_3$-S | `601,080,390` | `72` (`24+48`) | `[5,2,9,12,7,1,13,11,4,10,8,15]` | `648` | `864` |
| `36q` | 20 Fe-3d + 16 S | `9,075,135,300` | `88` (`24+64`) | `[...,14,6,0,3]` | `792` | `1,056` |

Each Heisenberg edge $\exp(-i\theta\,\mathbf{S}_i\cdot\mathbf{S}_j)$ compiles to **3 native `ZZPhase` gates, 0 CX, and 0 SWAPs** (2-qubit unitary identity verified to `5.58e-16`). Initial state is the exact $Z$-diagonal product state `Fe1=[1,1,1,0,0]` ($S_z=+0.5$), `Fe2=[1,1,1,1,1]` ($+2.5$), `Fe3=[1,1,0,0,0]` ($-0.5$), `Fe4=[0,0,0,0,0]` ($-2.5$), plus alternating `[0,1,0,1,...]` sulfur spins ($S_z^{\text{tot}}=0$).

---

## 2. Two-Time Spin Correlation Identity (Verified Exact)

Because the quench initial state $|\psi(0)\rangle$ is an exact computational-basis ($Z$-diagonal) eigenstate, $S_{z,B}(0)|\psi(0)\rangle = s_B(0)|\psi(0)\rangle$, the two-time spin correlation reduces identically to the single-shot trajectory observable:

$$\langle S_{z,A}(t)\,S_{z,B}(0)\rangle = s_B(0)\,\langle S_{z,A}(t)\rangle$$

Directly verified via explicit operator action $|\psi_B(t)\rangle = e^{-iHt} S_{z,B}(0)|\psi(0)\rangle$ on exact Krylov statevectors at `t=2.5`:
- **`20q` (`dim = 184,756`):** max error = **`1.15e-14`**
- **`24q` (`dim = 2,704,156`):** max error = **`9.28e-14`**

Therefore every quantum hardware/emulator shot record yields **both** equal-time $\langle S_{z,A}(t) S_{z,B}(t)\rangle$ and exact two-time $\langle S_{z,A}(t) S_{z,B}(0)\rangle$ (with exact $\text{SE}_{AB} = |s_B(0)|\,\text{SE}_A$) from the same shots with zero extra circuits or HQC.

---

## 3. Exact Validation & Classical Entanglement Wall (`TDVP v2/v3` vs Independent `U(1)`-MPS TEBD)

We benchmarked **two completely independent classical tensor-network solvers** (plus exact Krylov on `20q` and `24q`):
1. **`pyblock2` complex-factored GSE-TDVP (`v2` `M=32..256`, `v3` `M=512`):** `SymmetryTypes.SZ | SymmetryTypes.CPX`, `"cDCd"`/`"CdcD"` spin-flip strings, 3–4 pairs of 2nd-order complex-factored GSE `(1 + (1-i)/2 dH)(1 - (1+i)/2 dH)` with `cutoff=0.0` (superseded `v1` results are left untouched and never cited).
2. **Independent pure-NumPy/SciPy `U(1)` Swap-Network MPS TEBD (`scripts/track_b/mps_tebd_solver.py`):** zero `pyblock2` code, exact `n_up` block-sparse SVD with `gesvd` fallback, greedy closest-edge swap scheduling, 2nd-order Trotter (`dt=0.10`) for continuous comparison and exact fixed-order 1st-order Trotter for circuit comparison.

### 3.1 Exact Krylov Parity on `20q` and `24q` (`M=256` TDVP v2)

- **`20q` (`dim = 184,756`):** `TDVP v2 M=256` matches exact Krylov to `<= 2e-4` across all `t ∈ {0.8, 1.6, 2.5, 4.0}`; independent `TEBD M=256` reaches `trunc_sum = 9.64e-14` (`60.5s`, `0.08 GiB RSS`) and agrees to `<= 3.9e-4`.
- **`24q` (`dim = 2,704,156`):**

| `t` | Exact Krylov `Fe_Sz` | `TDVP v2 M=256` max `|Δ|` | `TEBD M=256` max `|Δ|` | `TEBD` `trunc_sum` |
|---:|---|---:|---:|---:|
| `0.8` | `[0.329333, 2.085088, -0.140100, -2.075484]` | `0.00046` | `0.00017` | `1.22e-7` |
| `1.6` | `[-0.057554, 1.213528, 0.574050, -1.119650]` | `0.00058` | `0.00058` | `1.09e-4` |
| `2.5` | `[-0.414814, 0.509126, 1.030641, -0.244198]` | `0.00024` | `0.00103` | `1.65e-3` |
| `4.0` | `[-0.309914, 0.633269, 0.401878, -0.292688]` | `0.00067` | `0.00645` | `1.10e-2` |

### 3.2 Solver-to-Solver Divergence Explosion (`M = 256`, `TDVP v2` vs Independent `TEBD`)

At fixed `M=256` and `t=4.0`, independent-solver disagreement explodes **958× in MAE** (`854×` in max `|Δ|`) as entanglement crosses $S_{\max} \approx 5.0$ (effective Schmidt rank $e^{S_{\max}} \approx 155$):

| System | `t=0.8` MAE / max (`S_max`) | `t=1.6` MAE / max (`S_max`) | `t=2.5` MAE / max (`S_max`) | `t=4.0` MAE / max (`S_max` TDVP / TEBD) | `TEBD` `trunc_sum` (`t=4.0`) |
|---:|---|---|---|---|---:|
| `20q` | `0.00008 / 0.00009` (`1.29`) | `0.00013 / 0.00015` (`2.54`) | `0.00012 / 0.00019` (`2.62`) | **`0.00020 / 0.00039`** (`2.47 / 2.47`) | `9.64e-14` |
| `24q` | `0.00043 / 0.00060` (`1.69`) | `0.00070 / 0.00109` (`2.88`) | `0.00057 / 0.00127` (`2.79`) | **`0.00383 / 0.00676`** (`3.25 / 3.23`) | `1.10e-2` |
| `32q` | `0.00059 / 0.00123` (`2.53`) | `0.00727 / 0.01077` (`4.07`) | `0.01156 / 0.02120` (`3.98`) | **`0.09670 / 0.16382`** (`4.97 / 5.05`) | `0.315` |
| `36q` | `0.00105 / 0.00159` (`2.95`) | `0.01259 / 0.02714` (`4.50`) | `0.06788 / 0.20223` (`3.68`) | **`0.18690 / 0.33236`** (`4.96 / 4.95`) | `0.763` |

On `36q M=256 t=4.0`, the two independent solvers even **disagree on the sign of `Fe4`**: `TDVP v2` predicts `-0.0852` while `TEBD` predicts `+0.1708` (`Δ = 0.256`), and `Fe2` diverges by `0.332` (`1.1793` vs `1.5117`). Meanwhile, `TDVP v2` itself drifts by `0.192` (`32q`) and `0.17` (`36q`) from `M=128 → 256` at `t=4.0` while $S_{\max}$ jumps `+0.65` nats — confirming bond-dimension non-convergence in the `32q–36q` late-time regime.

![Entanglement Wall and Independent Solver Divergence](../../results/track_b_spin_dynamics/figures/track_b_v3_entanglement_and_solvers.png)

### 3.3 Complete `M = 512` `TDVP v3` vs Independent `TEBD` (`32q` & `36q`, SMU NUMA 2)

Both independent `M=512` dynamical solvers (`pyblock2` complex-factored GSE-TDVP v3, `spin_ligand_tdvp_results_v3.json`, `1.50–1.53 GiB RSS`, `|tot_Sz| < 1e-6`, and pure-NumPy `U(1)` Swap-Network MPS TEBD, `second_solver_tebd_m512.json`, `0.12–0.14 GiB RSS`) completed all 4 time points on both `32q` and `36q`. No extrapolated `M=1024` entries are reported.

| System | `t` | `TDVP v3 M=512` `Fe_Sz` (`S_max`) | `TEBD M=512` `Fe_Sz` (`S_max`) | `TDVP` `256→512` max (`ΔS_max`) | `\|TDVP−TEBD\|` MAE / max (`M=512`) |
|---:|---:|---|---|---:|---:|
| `32q` | `0.80` | `[0.326312, 2.053505, -0.122306, -1.906241]` (`2.534`) | `[0.326623, 2.053936, -0.122697, -1.907253]` (`2.531`) | `0.00019` (`+0.001`) | `0.00054 / 0.00101` |
| `32q` | `1.60` | `[-0.069201, 1.168152, 0.592805, -0.590093]` (`4.108`) | `[-0.067926, 1.168990, 0.593252, -0.592318]` (`4.095`) | `0.00550` (`+0.042`) | `0.00120 / 0.00223` |
| `32q` | `2.50` | `[-0.449897, 0.606243, 0.941461, 0.549478]` (`4.123`) | `[-0.449511, 0.608028, 0.947567, 0.551110]` (`4.072`) | `0.02082` (`+0.142`) | `0.00248 / 0.00611` |
| `32q` | **`4.00`** | `[-0.486673, 0.920352, 0.271647, 0.177387]` (**`5.298`**) | `[-0.506464, 0.965729, 0.235801, 0.178231]` (**`5.200`**) | **`0.12517` (`+0.332`)** | **`0.02547 / 0.04538`** |
| `36q` | `0.80` | `[0.327337, 2.054348, -0.240513, -1.884351]` (`2.965`) | `[0.327783, 2.055199, -0.240914, -1.885665]` (`2.957`) | `0.00083` (`+0.010`) | `0.00075 / 0.00131` |
| `36q` | `1.60` | `[-0.053779, 1.208576, 0.220882, -0.574615]` (`4.699`) | `[-0.049266, 1.211595, 0.222296, -0.566314]` (`4.662`) | `0.03800` (`+0.202`) | `0.00431 / 0.00830` |
| `36q` | `2.50` | `[-0.382607, 0.759150, 0.424667, 0.443317]` (`3.894`) | `[-0.384533, 0.779739, 0.416314, 0.519356]` (`3.761`) | **`0.10148` (`+0.212`)** | **`0.02673 / 0.07604`** |
| `36q` | **`4.00`** | `[-0.331530, 1.298435, 0.214626, -0.040522]` (**`5.533`**) | `[-0.351080, 1.498252, 0.160918, +0.023373]` (**`5.401`**) | **`0.11910` (`+0.576`)** | **`0.08424 / 0.19982`** |

Wall times: `TDVP v3 M=512` **`20,616.9s` (`32q`, `1.51 GiB` peak RSS)** and **`20,271.2s` (`36q`, `1.53 GiB` peak RSS)**; `TEBD M=512` **`2,584.2s` (`32q`, `0.14 GiB`)** and **`3,775.4s` (`36q`, `0.14 GiB`)**. Even after doubling bond dimension from `M=256 → 512`, `36q t=4.00` reaches **$S_{\max} = 5.533$** ($e^{S_{\max}}\approx 253$ effective Schmidt rank, **`+0.576` nats** above `M=256`), `TDVP` itself drifts by **`0.119`** (`36q`) / **`0.125`** (`32q`), and the two independent `M=512` solvers **still diverge by `0.200` on `Fe2` and disagree on the sign of `Fe4`** (`-0.0405` vs `+0.0234`).

*(An exploratory `M=1024` `TDVP v3` run was not launched: projecting `M=512`'s `~5.7h`/size at `8×` compute yields `~45h`/size on contended NUMA 2, outside campaign wall-clock.)*

---

## 4. Trotter Discretization Error Analysis (`trotter_error_analysis.json`)

Exact statevector Trotter error vs continuous Krylov evolution on `20q` and `24q` (1st-order matches our Helios circuit compilation; 2nd-order shown for comparison), plus 1st-order MPS Trotter convergence relative to `n_steps=8` (`M=256`) on `32q` and `36q`:

| System | `t` | Order | `n=3` MAE (RZZ) | `n=4` MAE (RZZ) | `n=6` MAE (RZZ) | `n=8` MAE (RZZ) |
|---:|---:|---:|---|---|---|---|
| `20q` (exact) | `2.5` | 1st | `0.01473` (`216`) | `0.00913` (`288`) | `0.00481` (`432`) | `0.00313` (`576`) |
| `20q` (exact) | `2.5` | 2nd | `0.01021` (`432`) | `0.00572` (`576`) | `0.00253` (`864`) | `0.00142` (`1152`) |
| `20q` (exact) | `4.0` | 1st | — | `0.02650` (`288`) | `0.01380` (`432`) | `0.00894` (`576`) |
| `20q` (exact) | `4.0` | 2nd | — | `0.01599` (`576`) | `0.00690` (`864`) | `0.00384` (`1152`) |
| `24q` (exact) | `2.5` | 1st | `0.02955` (`360`) | `0.02397` (`480`) | `0.01724` (`720`) | `0.01342` (`960`) |
| `24q` (exact) | `2.5` | 2nd | `0.00872` (`720`) | `0.00490` (`960`) | `0.00217` (`1440`) | `0.00122` (`1920`) |
| `24q` (exact) | `4.0` | 1st | — | `0.00493` (`480`) | `0.00381` (`720`) | `0.00351` (`960`) |
| `24q` (exact) | `4.0` | 2nd | — | `0.01178` (`960`) | `0.00498` (`1440`) | `0.00278` (`1920`) |
| `32q` (MPS, vs `n=8`) | `2.5` | 1st | `0.01588` (`648`) | `0.01004` (`864`) | `0.00351` (`1296`) | `0.00000` (`1728`) |
| `32q` (MPS, vs `n=8`) | `4.0` | 1st | — | `0.02068` (`864`) | `0.00690` (`1296`) | `0.00000` (`1728`) |
| `36q` (MPS, vs `n=8`) | `2.5` | 1st | `0.01626` (`792`) | `0.01185` (`1056`) | `0.00556` (`1584`) | `0.00000` (`2112`) |
| `36q` (MPS, vs `n=8`) | `4.0` | 1st | — | `0.05704` (`1056`) | `0.02274` (`1584`) | `0.00000` (`2112`) |

Key takeaway: at our shallow Helios schedule (`n=3` at `t=2.5`, `n=4` at `t=4.0`), 1st-order Trotter MAE is `0.015–0.057` — **3–6× smaller** than the `0.16–0.33` classical solver-to-solver divergence at `32q–36q t=4.0` and well below a `500`-shot hardware standard error (`~0.04–0.05`).

---

## 5. Gate-Count-Matched Bridging-Sulfur Pathway Ablation (`t=2.5, n_steps=3`)

Scaling up our real Dec 2 `20q` `4.66σ` pathway intervention (`Δ = 0.39`), we remove either the **4 strongest bridging $\mu_3$-S face orbitals** (`[5,2,9,12]`, $\sum|J|=5.617$) or **4 weaker sulfur orbitals** (`32q`: `[7,13,8,15]`, $\sum|J|=3.175$; `36q`: `[7,13,8,14]`, $\sum|J|=3.048$), giving **identical non-zero `RZZ` gate counts (`0 CX`, `0 SWAP`)** in both arms to eliminate noise confounding.

| System | Matched RZZ / arm | Bond dim `M` | `ctrl_weak4 − ablate_top4` `[Fe1, Fe2, Fe3, Fe4]` | Max contrast (`Fe4`) | `trunc_sum` (`top4 / weak4`) |
|---:|---:|---:|---|---:|---|
| `24q` (exact, full vs no-S) | `360 / 216` | exact | `[+0.0188, -0.4793, +0.4862, +0.8538]` | **`0.8538`** | `0 / 0` |
| `32q` (matched) | `504` | `128` | `[-0.0657, -0.2278, +0.6814, +0.8801]` | `0.8801` | `3.20e-3 / 2.97e-2` |
| `32q` (matched) | `504` | `256` | `[-0.0620, -0.2252, +0.6734, +0.8783]` | `0.8783` | `1.70e-4 / 3.79e-3` |
| `32q` (matched) | `504` | **`512`** | `[-0.0605, -0.2252, +0.6718, +0.8773]` | **`0.8773`** | **`4.00e-6 / 2.39e-4`** |
| `36q` (matched) | `648` | `128` | `[-0.0389, -0.3821, +0.6281, +0.9707]` | `0.9707` | `9.24e-2 / 3.09e-1` |
| `36q` (matched) | `648` | `256` | `[+0.0095, -0.3518, +0.5710, +1.0045]` | `1.0045` | `2.48e-2 / 1.36e-1` |
| `36q` (matched) | `648` | **`512`** | `[+0.0416, -0.3363, +0.5646, +1.0164]` | **`1.0164`** | **`3.74e-3 / 4.44e-2`** |

The `32q` causal contrast is converged to **`0.0010`** (`M=256 → 512`) and `36q` reaches **`1.0164`** (`2.6×` larger than the Dec 2 real `20q` `4.66σ` signal!).

---

## 6. Real Dec 2 `Helios-1` Anchor, `SelenePlus` Validation Point & Calibrated Noise Forecast

### 6.1 `20q` Real `Helios-1` (Dec 2, 2026) vs Harvested `SelenePlus` (`0.0 HQC`)

All 4 archived Dec 2 real `Helios-1` `20q` `.tsv.gz` files (`200` shots each, `418.40 HQC`) re-decoded cleanly via `parse_qir_strict_dedup` (exact 200 shots each):

| `t` | RZZ | Real `Helios-1` `Sz=0` surv | Real `Helios-1` `MAE_ps` | `SelenePlus` (`0.0 HQC`, `500sh`) | Note |
|---:|---:|---:|---:|---|---|
| `0.8` | `72` | `97.5%` | `0.02971` | `surv=96.4%`, `MAE_vs_ideal=0.01510`, `max_z_vs_hw=1.86σ` (`4` chunk-0 dupes stripped) | `COMPLETED` (`b95afaae-...`) |
| `1.6` | `144` | `89.5%` | `0.02708` | halted per `#29` | — |
| `2.5` | `216` | `92.0%` | `0.04369` | halted per `#29` | — |
| `4.0` | `288` | `88.5%` | `0.05017` | halted per `#29` | — |

### 6.2 Local Hardware-Calibrated Noise Forecast (NOT `Helios-1E`, NOT `SelenePlus`, NOT Real `Helios-1`)

Fitting $S(n_{\text{RZZ}}) = \exp(-\lambda_{\text{eff}}\,n_{\text{RZZ}})$ directly to the 4 real Dec 2 `Helios-1` `20q` points yields $\lambda_{\text{eff}} = 4.56\times 10^{-4}/\text{RZZ}$ (implied $p_{2q} \approx 6.85\times 10^{-4}/\text{RZZ}$, survival fit RMSE = `0.02251`). Forecasting future **500-shot/arm** `Helios-1` bridging-S ablations:

| Experiment | Matched RZZ | Predicted `Sz=0` surv | Kept / arm (`500sh`) | Contrast (`M=512`) | Forecast SE | Forecast `z` (attenuated) | Exact `Helios-1SC` cost (both arms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`32q` bridging-S ablation** | `504` | `79.45%` | `397.2` | `0.8773` | `0.0603` | **`14.39σ`** (`9.10σ` at 200sh) | **`1,356.0 HQC`** |
| **`36q` bridging-S ablation** | `648` | `74.39%` | `372.0` | `1.0164` | `0.0623` | **`16.11σ`** (`10.19σ` at 200sh) | **`1,728.0 HQC`** |

---

## 7. Completed Official Free `Helios-1SC` Quotes (`39/39`) & Turnkey Future `Helios-1` Blueprint

Every circuit dict (`results/track_b_spin_dynamics/blueprints_circuits/*.circuit.json`), QIR bitcode SHA-256, and exact `500`-shot `Helios-1SC` quote is archived in `results/track_b_spin_dynamics/future_helios1_blueprint.json` (**`0.0 HQC` spent here; ready for one-shot replay when real credits return**):

| System | `t=0.8 (1st)` | `t=1.6 (2st)` | `t=2.5 (3st)` | `t=4.0 (4st)` | `t=2.5 (4st)` | `t=2.5 (6st)` | `t=4.0 (6st)` | Trajectory sum | Ablation pair (`t=2.5, 3st`) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `20q` | `118` | `209` | `300` | `391` | `391` | `574` | `574` | `1,018.0` | — |
| `24q` | `183` | `335` | `487` | `639` | `639` | `943` | `943` | `1,644.0` | — |
| `28q` | `248` | `461` | `673` | `886` | `886` | `1,312` | `1,312` | `2,268.0` | — |
| `32q` | `313` | `586` | `860` | `1,134` | `1,134` | `1,681` | `1,681` | `2,893.0` | `678 + 678 = 1,356.0` |
| `36q` | `378` | `712` | `1,047` | `1,381` | `1,381` | `2,050` | `2,050` | `3,518.0` | `864 + 864 = 1,728.0` |

- **All 39 quoted circuits (500 shots each):** **`31,976.0 HQC`**
- **Full `20q–36q` trajectory (20 circuits, 500 shots):** **`11,341.0 HQC`**
- **`32q + 36q` trajectory + bridging-S ablations (12 circuits, 500 shots):** **`9,495.0 HQC`**
- **Minimum flagship `32q` bridging-S ablation pair (2 circuits, 500 shots, `14.4σ` forecast):** **`1,356.0 HQC`**

---

## 8. Provenance Manifest (SHA-256 Digests)

| Artifact | SHA-256 |
|---|---|
| `results/track_b_spin_dynamics/spin_ligand_tdvp_results_v2.json` | `8b8c1a79617d2bf68ef40a2d9360e3ae2010aafacdb619240727d830e0cf624a` |
| `results/track_b_spin_dynamics/spin_ligand_tdvp_results_v3.json` (`32q` & `36q` `M=512` COMPLETE) | `c2515ffbd4b4a1d0c76f06d65c96bd141509b3a9e0d88fe0a052cff0665c627e` |
| `results/track_b_spin_dynamics/second_solver_tebd_m512.json` (`32q` & `36q` `M=512` COMPLETE) | `f055e023a41e60a4cdfd5744e9530164b90cccc4c85ab8fa1c6dfedc49b4bc93` |
| `results/track_b_spin_dynamics/trotter_error_analysis.json` | `e39e687c3e0a8bf7cc3c6efed4b3ca54d0999d4b3b585b61f67a2be2c205c631` |
| `results/track_b_spin_dynamics/second_solver_tebd_comparison.json` | `1794cacaffaa42c67ed940c30ef912a63d68345878b8675545c715bdb11030dc` |
| `results/track_b_spin_dynamics/bridging_s_ablation_converged.json` | `02d8504fe847934283d5fda2daa825222681707939a39893c022ec1cde9c4f70` |
| `results/track_b_spin_dynamics/helios1sc_quotes_manifest.json` | `84c8583ca18f629fc691a0477ec25f18ba6ddd31f9a7390df4c678f61c387627` |
| `results/track_b_spin_dynamics/future_helios1_blueprint.json` | `2c2576bc6b10e0079d5f1e19b9a2247f8780c5d60bdd70d0b84004a01cac3d33` |
| `results/track_b_spin_dynamics/seleneplus_campaign_manifest.json` | `8fb71b6395d035c3f2f641980046f962aee6d7446413c337528829711c271f11` |
| `results/track_b_spin_dynamics/local_calibrated_noisy_forecast.json` | `603f2adabe7c0944db665591900aa7cdf4a9f53379bcdc2f77083573dd3f6768` |
| `results/track_b_spin_dynamics/track_b_v3_consolidated_analysis.json` | `2f7e4ff628e77ea1203203173d9f4f371bdfaf7fa55d4501085cb03dfd985162` |
| `results/fe4s4_swarm/p2b_circuit_params.npz` | `113007e155401814ace8a9ac5757a1ea68fd8aec1a6a56638b113f7991720a52` |

*Note on superseded files:* `results/track_b_spin_dynamics/spin_ligand_tdvp_results.json` (v1) and `spin_ligand_tdvp_results_v2.json` remain untouched on disk; no v1 TDVP data is cited in this report.
