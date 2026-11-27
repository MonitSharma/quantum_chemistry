# N₂ cc-pVDZ CAS(14e,28o) [56q]: Milestone 4 — Live `Helios-2E` Spin-Adapted QRE, VGSQD Cross-Geometry Reuse, D2h-COO & Phase-Sensitive Mixed Estimator

**Date:** 2026-11-28  
**Owner:** `n2` (Swarm Campaign)  
**Lane:** `deployable` (strictly Hamiltonian-only `M=250` SU(2) DMRG D2h-NO + D2h-COO rotated directly from pinned QAT tracker FCIDUMPs, stamped with `classical-provenance/1` + `parent_basis_sha256`; **ZERO oracle leakage**, verified by fresh replay across all 8 persisted states)  
**Quantum Backend:** Quantinuum `Helios-2E` emulator + `Helios-2SC` syntax checker ONLY (**`real_qpu_submissions = 0`** strictly enforced by `assert_emulator_only`)  
**Certificates:** Part A `results/n2_swarm/helios_vgsqd/m4_part_a_cert.json` (audited PASS `#90`); **Part B1 `results/n2_swarm/helios_vgsqd/m4_part_b_cert.json`** (all 4 anchors + 72-pt Mixed Estimator + 8/8 fresh replays)  
**Active Addendum (Part B2):** Zero-shot VGSQD transfer onto the 5 held-out geometries (`0.80, 0.90, 1.00, 1.20, 2.50 Å`, `K=500, 1500`) + 18-state replay is actively completing on SMU NUMA 2 (`wrapper PID 3915144`).

## 1. 56-Qubit `Helios-2E` MPS `chi` Convergence & `QSystemErrorModel` Calibration (`R = 2.00 Å`, 4/4 DONE)

All 4 calibration runs execute the exact 56-qubit Spin-Adapted QRE circuit (`434` gates, `196` 2-qubit gates, `depth = 153`, QIR bitcode SHA-256 `ec27ffbb88046be950b7143bf890122ffe5714881096b1bc167e96069ad995ef`, `precision = 64`, `100` shots each):

| Run Name | `chi` | Error Model | Valid `(7a,7b)` | Retention | Distinct Dets | TVD vs `chi=128` | Max Orbital Marg Diff | Mass in `chi=128` Support | Cost (HQC) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `n2_2-00_qre_chi32_noiseless` | 32 | NoErrorModel | 100/100 | 100.0% | 12 | 0.1500 | 0.16000 | 98.00% | 66.88 |
| `n2_2-00_qre_chi64_noiseless` | 64 | NoErrorModel | 100/100 | 100.0% | 14 | 0.2000 | 0.14000 | 97.00% | 66.88 |
| `n2_2-00_qre_chi128_noiseless` | 128 | NoErrorModel | 100/100 | 100.0% | 13 | 0.0000 | 0.00000 | 100.00% | 66.88 |
| `n2_2-00_qre_chi64_noisy` | 64 | QSystemErrorModel | 84/100 | 84.0% | 12 | 0.2181 | 0.14524 | 98.81% | 66.88 |

**Calibration Verdict:** On 56 qubits (`196` 2q gates), `chi=32/64/128` noiseless achieve **100.0% (`300/300`)** exact `(7a,7b)` conservation (`97.0%–98.0%` mass in `chi=128` support). Under full **`QSystemErrorModel`**, **`84.0%` (`84/100`)** survive exact `(7a,7b)` post-selection, with **`98.81%` (`83/84`)** of surviving mass inside the `chi=128` noiseless support.

## 2. 56-Qubit `Helios-2E` 4-Geometry Anchor Suite & VGSQD Cross-Geometry Pool (`8/8` DONE, `12/12` Total = `949.28 HQC`)

| Run Name | Geometry | Ansatz | 2q Gates | Depth | Valid `(7a,7b)` | Distinct Dets | Unique Half-Strings | Cost (HQC) | Samples SHA-256 (prefix) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `n2_qre_r0_1-10` | 1.10A | `spin_adapted_qre` | 196 | 153 | 150/150 (100.0%) | 6 | 6 | 97.82 | `30724a7e056f…` |
| `n2_lucj_r0_1-10` | 1.10A | `lucj_1layer_baseline` | 136 | 65 | 150/150 (100.0%) | 5 | 3 | 72.62 | `e1103b2aafc7…` |
| `n2_qre_r0_1-50` | 1.50A | `spin_adapted_qre` | 196 | 155 | 150/150 (100.0%) | 10 | 11 | 97.82 | `111fd86d1fa7…` |
| `n2_lucj_r0_1-50` | 1.50A | `lucj_1layer_baseline` | 136 | 54 | 150/150 (100.0%) | 7 | 5 | 72.62 | `afc48e0ea71e…` |
| `n2_qre_r0_2-00` | 2.00A | `spin_adapted_qre` | 196 | 153 | 150/150 (100.0%) | 14 | 14 | 97.82 | `31f424cf6454…` |
| `n2_lucj_r0_2-00` | 2.00A | `lucj_1layer_baseline` | 136 | 54 | 150/150 (100.0%) | 23 | 11 | 72.62 | `7ccc0399ebc8…` |
| `n2_qre_r0_3-00` | 3.00A | `spin_adapted_qre` | 196 | 177 | 150/150 (100.0%) | 10 | 10 | 97.82 | `127595771f1f…` |
| `n2_lucj_r0_3-00` | 3.00A | `lucj_1layer_baseline` | 136 | 67 | 150/150 (100.0%) | 9 | 6 | 72.62 | `1a46ae220272…` |

**VGSQD Cross-Geometry Reuse (`arXiv:2610.38701`):** Universal D2h natural-orbital symmetry ordering (`UNIVERSAL_ORBSYM`) enables 1-to-1 half-string transfer across all 9 bond lengths with zero remapping. Spin-Adapted QRE (`2611.12672` + `2611.18071`) yields **1.3×–2.2× more unique valid half-strings per geometry** than 1-layer LUCJ (`2607.21337`), and pooling across the 4 anchors produces **`26` unique QRE half-strings (`676`-dim raw grid)** — a strict superset (`17/17`) of pooled LUCJ.

## 3. Complete 4-Anchor Strictly Matched Attribution (`1.10, 1.50, 2.00, 3.00 Å`, `65/65` Solves PASS)

Across all 4 anchor geometries, deployable `M=250` SU(2) DMRG D2h-NO + 4-cycle D2h-preserving Core-Optimized Orbitals (`arXiv:2605.22977`) lowered the compact `K=40` spin-complete core energy by **`+11.1014 mEh`** (`1.10 Å`, `16.0s`), **`+5.1840 mEh`** (`1.50 Å`, `9.1s`), **`+8.3423 mEh`** (`2.00 Å`, `4.4s`), and **`+0.0562 mEh`** (`3.00 Å`, `3.0s`). All `65/65` variational solves (`19` raw + `46` expanded) passed Gate 4 (`|<S^2>| <= 1.60e-14`) and Gate 5 (`physical_residual <= 3.83e-8 Eh`) using exact spin-complete masking `[P_mask, S^2] == 0` and spin-flip-symmetric Davidson (`C == +C.T` for `S=0`, `N_a=N_b=7`).

### 3a. Raw Quantum Support (Zero Classical Expansion) & Matched `K=2500` Attribution

| Geom | Arm | Raw `D_raw` | Raw `E` (Eh) | Raw Gain vs LUCJ | Expanded `K=1500` (`D`) | `E(K=1500)` (Eh) | Expanded `K=2500` (`D`) | `E(K=2500)` (Eh) | Max `|<S^2>|` | Max Res (Eh) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.10A | `classical_control` | 1 | `-108.953036` | -60.24 mEh | 111,480 | `-109.268902098` | 306,952 | `-109.272223001` | `1.60e-14` | `5.48e-09` |
| 1.10A | `lucj_single` | 7 | `-109.013276` | +0.00 mEh | 111,480 | `-109.268902098` | — | — | `5.33e-15` | `4.42e-09` |
| 1.10A | `qre_single` | 26 | `-109.020354` | +7.08 mEh | 111,672 | `-109.268886260` | — | — | `1.07e-14` | `9.45e-09` |
| 1.10A | `vgsqd_pooled_qre` | 326 | `-109.078781` | +65.50 mEh | 111,672 | `-109.268886260` | 306,952 | `-109.272223001` | `7.99e-15` | `9.85e-09` |
| 1.50A | `classical_control` | 1 | `-108.676267` | -156.85 mEh | 114,220 | `-109.109502039` | 306,790 | `-109.115258384` | `1.33e-14` | `3.83e-08` |
| 1.50A | `lucj_single` | 15 | `-108.833114` | +0.00 mEh | 114,476 | `-109.109485738` | — | — | `3.55e-15` | `3.53e-08` |
| 1.50A | `qre_single` | 75 | `-108.871138` | +38.02 mEh | 114,416 | `-109.109483162` | — | — | `4.44e-15` | `3.31e-08` |
| 1.50A | `vgsqd_pooled_qre` | 326 | `-108.905244` | +72.13 mEh | 114,488 | `-109.109483819` | 306,929 | `-109.115260243` | `1.15e-14` | `3.60e-08` |
| 2.00A | `classical_control` | 1 | `-108.314486` | -390.13 mEh | 114,422 | `-108.950513884` | 303,280 | `-108.962717630` | `7.11e-15` | `1.56e-08` |
| 2.00A | `lucj_single` | 85 | `-108.704619` | +0.00 mEh | 114,422 | `-108.950513884` | — | — | `1.78e-15` | `1.56e-08` |
| 2.00A | `qre_single` | 120 | `-108.725540` | +20.92 mEh | 114,422 | `-108.950513884` | — | — | `1.78e-15` | `1.98e-08` |
| 2.00A | `vgsqd_pooled_qre` | 326 | `-108.755356` | +50.74 mEh | 114,843 | `-108.950517992` | 303,280 | `-108.962717630` | `7.99e-15` | `1.92e-08` |
| 2.00A | `ablation_no_only` | 326 | `-108.746208` | +41.59 mEh | 115,637 | `-108.951585444` | — | — | `5.33e-15` | `1.80e-08` |
| 2.00A | `qre_noisy_chi64` | 80 | `-108.720376` | +15.76 mEh | 114,422 | `-108.950513884` | — | — | `1.78e-15` | `1.56e-08` |
| 2.00A | `qre_ideal_chi128` | 110 | `-108.729607` | +24.99 mEh | 114,422 | `-108.950513884` | — | — | `1.78e-15` | `1.56e-08` |
| 3.00A | `classical_control` | 1 | `-107.946672` | -547.04 mEh | 156,928 | `-108.925164544` | 356,875 | `-108.939318140` | `5.33e-15` | `1.84e-08` |
| 3.00A | `lucj_single` | 28 | `-108.493716` | +0.00 mEh | 156,928 | `-108.925164544` | — | — | `3.55e-15` | `1.84e-08` |
| 3.00A | `qre_single` | 58 | `-108.495165` | +1.45 mEh | 156,928 | `-108.925164544` | — | — | `3.55e-15` | `1.84e-08` |
| 3.00A | `vgsqd_pooled_qre` | 326 | `-108.715601` | +221.88 mEh | 156,928 | `-108.925164544` | 356,875 | `-108.939318140` | `1.78e-15` | `1.84e-08` |

**Honest Gate-7 Attribution Findings (4 Anchors):**
1. **Raw Quantum Support (`zero classical expansion`):** Across the entire N₂ dissociation curve, **Spin-Adapted QRE** outperforms 1-layer LUCJ by **`-7.08 mEh`** (`1.10 Å`), **`-38.02 mEh`** (`1.50 Å`), **`-20.92 mEh`** (`2.00 Å`), and **`-1.45 mEh`** (`3.00 Å`), and **VGSQD cross-geometry pooling** beats single-geometry QRE by **`-58.43 mEh`** (`1.10 Å`), **`-34.11 mEh`** (`1.50 Å`), **`-29.82 mEh`** (`2.00 Å`), and **`-220.44 mEh`** (`3.00 Å`) — and beats 1-layer LUCJ by **`-50.74 to -221.88 mEh`** at **zero extra quantum shots** per geometry.
2. **`QSystemErrorModel` Noisy vs Ideal `chi=128` (`2.00 Å`):** Even under full 56-qubit `QSystemErrorModel` hardware noise (`84/100` valid shots), `qre_noisy_chi64` (`D_raw=80`, `-108.720376 Eh`) stays within **`+9.23 mEh`** of noiseless `qre_ideal_chi128` (`D_raw=110`, `-108.729607 Eh`), **still beats noiseless 1-layer LUCJ (`-108.704619 Eh`) by `-15.76 mEh`**, and converges to the exact same expanded `K=1500` energy (`-108.950513884 Eh`, `0.00 µEh` difference).
3. **Honest D2h-COO vs D2h-NO Crossover (`2.00 Å`):** On the compact core (`K=40`, `+8.34 mEh`) and raw quantum support (`D=326`, **`-9.15 mEh`** better than `ablation_no_only`), D2h-COO wins decisively. At larger expanded subspaces (`K=500`, `K=1501`), deployable `D2h-NO (M=250)` (`ablation_no_only`, `-108.951585 Eh`) slightly outperforms `K=40`-optimized D2h-COO (`-108.950518 Eh`) by `-1.07 mEh` because optimizing orbitals strictly on a `K=40` core slightly over-specializes to static core correlation vs `K=1500` dynamic correlation.
4. **Honest Matched `K=2500` (`D = 303k–357k`) Classical-Control Parity (`X_Q`):** Once Epstein-Nesbet spatial-pattern expansion reaches `K=2500`, `vgsqd_pooled_qre` and `classical_control` reach parity across all 4 geometries: `X_Q = 0.00 µEh` (`1.10 Å`, `2.00 Å`, `3.00 Å`) and `+1.86 µEh` (`1.50 Å`, attributable to `+139` dets from `K=2501` vs `2500` pattern rounding). Sampling-only quantum advantage vanishes once classical EN-PT2 expansion dominates, motivating the non-sampling Phase-Sensitive Mixed Estimator below.

## 4. Independent Fresh-Process Replay of All 8 Persisted `K=2500` States (Gates 1–5: `8/8 PASS`)

Executed in a completely independent fresh Python process (`m4_vgsqd_driver.py --mode replay`, `m4_replay_receipt_4anchors.json`, `wall = 166.91s`, `peak_rss = 0.946 GiB`). Every `.npz` state verified pinned QAT FCIDUMP SHA-256, `U` orthogonality (`< 1e-12`), `verified_lane == "deployable"`, `basis_identity`, exact raw norm (`1.0`), Rayleigh energy (`|ΔE| < 1e-8`), exact singlet `<S^2>`, and unpenalized physical projected residual (`< 1e-7 Eh`):

| Persisted State File (SMU `/home/hclau/swarm_runs/n2/m4_vgsqd_final/states/`) | Geom | Verified Lane | Dim `D` | Fresh Replay `E` (Eh) | `|ΔE|` (Eh) | `<S^2>` | Phys Residual (Eh) | State SHA-256 (prefix) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| `n2_1-10_ctrl_K2500.npz` | `1-10` | `deployable` | 306,952 | `-109.272223001` | `0.00e+00` | `1.60e-14` | `5.48e-09` | `2ef5e47db25c…` | **PASS** |
| `n2_1-10_vgsqd_K2500.npz` | `1-10` | `deployable` | 306,952 | `-109.272223001` | `0.00e+00` | `0.00e+00` | `5.41e-09` | `fd29e3c17b4d…` | **PASS** |
| `n2_1-50_ctrl_K2500.npz` | `1-50` | `deployable` | 306,790 | `-109.115258384` | `0.00e+00` | `1.33e-14` | `3.83e-08` | `b2c890074fe4…` | **PASS** |
| `n2_1-50_vgsqd_K2500.npz` | `1-50` | `deployable` | 306,929 | `-109.115260243` | `0.00e+00` | `7.99e-15` | `3.46e-08` | `ff03d4fdcb78…` | **PASS** |
| `n2_2-00_ctrl_K2500.npz` | `2-00` | `deployable` | 303,280 | `-108.962717630` | `0.00e+00` | `7.11e-15` | `1.41e-08` | `28d5099fb2fc…` | **PASS** |
| `n2_2-00_vgsqd_K2500.npz` | `2-00` | `deployable` | 303,280 | `-108.962717630` | `0.00e+00` | `-7.99e-15` | `1.42e-08` | `22a1148fd06f…` | **PASS** |
| `n2_3-00_ctrl_K2500.npz` | `3-00` | `deployable` | 356,875 | `-108.939318140` | `0.00e+00` | `-5.33e-15` | `1.47e-08` | `dbc1ac5a7bc2…` | **PASS** |
| `n2_3-00_vgsqd_K2500.npz` | `3-00` | `deployable` | 356,875 | `-108.939318140` | `0.00e+00` | `-1.78e-15` | `1.47e-08` | `b57c363c134a…` | **PASS** |

## 5. Full 4-Geometry Phase-Sensitive Mixed Estimator (`arXiv:2610.26689`, 72/72 Points)

Across all 4 anchor geometries (`1.10, 1.50, 2.00, 3.00 Å`), we propagate the deployable CAS(6e,6o) singlet (`<S^2> = 0.0`) under exact 25-step Lanczos unitary evolution `|Psi(t)> = exp(-i t H_ambient) |Phi_CAS>` inside the `K=500` spin-complete ambient manifold (`m4_mixed_estimator_4anchors.json`, `wall = 248.9s`, `peak_rss = 0.437 GiB`). Per Gate 5 & `#90`, **every row is benchmarked explicitly against `E_0(H_ambient)`** to flag non-variational spectral overshoot (`E_mix < E_0(H_ambient)`):

| Geom | Basis | `t` | `ref_D` | `E_ref` (Eh) | `\|<Phi_ref\|Psi(t)>\|` | `E_mix` (Eh, phase-aligned) | `E_0(H_amb)` (Eh) | `E_mix - E_0(H_amb)` (mEh) | `||(H - E_ref)Phi_ref||_1` (Eh) | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1.10A | `d2h_no` | 0.4 | 4,361 | `-109.232074` | 0.9714 | `-109.259005` | `-109.257001` | -2.00 | 12.28 | **Overshoot < E_0(H_amb)** |
| 1.10A | `d2h_no` | 0.8 | 4,361 | `-109.232074` | 0.9676 | `-109.270585` | `-109.257001` | -13.58 | 12.28 | **Overshoot < E_0(H_amb)** |
| 1.10A | `d2h_coo` | 0.4 | 4,346 | `-109.237355` | 0.9728 | `-109.259144` | `-109.257698` | -1.45 | 11.72 | **Overshoot < E_0(H_amb)** |
| 1.10A | `d2h_coo` | 0.8 | 4,346 | `-109.237355` | 0.9699 | `-109.268527` | `-109.257698` | -10.83 | 11.72 | **Overshoot < E_0(H_amb)** |
| 1.50A | `d2h_no` | 0.4 | 4,624 | `-109.055493` | 0.9678 | `-109.086315` | `-109.089019` | +2.70 | 12.89 | Above E_0(H_amb) (no overshoot) |
| 1.50A | `d2h_no` | 0.8 | 4,624 | `-109.055493` | 0.9602 | `-109.111030` | `-109.089019` | -22.01 | 12.89 | **Overshoot < E_0(H_amb)** |
| 1.50A | `d2h_coo` | 0.4 | 4,602 | `-109.058062` | 0.9678 | `-109.085796` | `-109.089022` | +3.23 | 12.52 | Above E_0(H_amb) (no overshoot) |
| 1.50A | `d2h_coo` | 0.8 | 4,602 | `-109.058062` | 0.9607 | `-109.109122` | `-109.089022` | -20.10 | 12.52 | **Overshoot < E_0(H_amb)** |
| 2.00A | `d2h_no` | 0.4 | 5,378 | `-108.849166` | 0.9439 | `-108.893155` | `-108.904439` | +11.28 | 15.65 | Above E_0(H_amb) (no overshoot) |
| 2.00A | `d2h_no` | 0.8 | 5,378 | `-108.849166` | 0.9305 | `-108.938220` | `-108.904439` | -33.78 | 15.65 | **Overshoot < E_0(H_amb)** |
| 2.00A | `d2h_coo` | 0.4 | 5,727 | `-108.849626` | 0.9506 | `-108.893914` | `-108.904034` | +10.12 | 15.74 | Above E_0(H_amb) (no overshoot) |
| 2.00A | `d2h_coo` | 0.8 | 5,727 | `-108.849626` | 0.9375 | `-108.937893` | `-108.904034` | -33.86 | 15.74 | **Overshoot < E_0(H_amb)** |
| 3.00A | `d2h_no` | 0.4 | 7,974 | `-108.785866` | 0.9860 | `-108.820159` | `-108.849148` | +28.99 | 14.42 | Above E_0(H_amb) (no overshoot) |
| 3.00A | `d2h_no` | 0.8 | 7,974 | `-108.785866` | 0.9679 | `-108.873553` | `-108.849148` | -24.41 | 14.42 | **Overshoot < E_0(H_amb)** |
| 3.00A | `d2h_coo` | 0.4 | 7,974 | `-108.785789` | 0.9860 | `-108.820026` | `-108.849123` | +29.10 | 14.43 | Above E_0(H_amb) (no overshoot) |
| 3.00A | `d2h_coo` | 0.8 | 7,974 | `-108.785789` | 0.9679 | `-108.873369` | `-108.849123` | -24.25 | 14.43 | **Overshoot < E_0(H_amb)** |

**Complete 72-Point Mixed Estimator Scientific Disclosures (`#76`, `#90`):**
1. **Non-Overshooting Regime (`23/72` points strictly above `E_0(H_ambient)`):** At `t = 0.4`, every stretched geometry (`1.50, 2.00, 3.00 Å`) across both bases and all `ref_D` stays strictly above `E_0(H_ambient)` while recovering substantial ambient correlation: e.g., at `ref_K=200` in D2h-COO, `1.50 Å` (`ref_D=4,602`, `|ov|=0.9678`) lowers `E_ref` by **`+27.73 mEh`** (`+3.23 mEh` above `E_0`), `2.00 Å` (`ref_D=5,727`, `|ov|=0.9506`) lowers `E_ref` by **`+44.29 mEh`** (`+10.12 mEh` above `E_0`), and `3.00 Å` (`ref_D=7,974`, `|ov|=0.9860`) lowers `E_ref` by **`+34.24 mEh`** (`+29.10 mEh` above `E_0`).
2. **Explicit Non-Variational Overshoot Flagging (`49/72` points `< E_0(H_ambient)`, `8/72` `< FCI`):** Overshoots below `E_0(H_ambient)` span `0.80–107.77 mEh` across all 72 points (`0.80–33.86 mEh` at `ref_K=200`, including all `t = 0.8` points and `1.10 Å` `t=0.4` `ref_K=200`). Because `|Psi(t)>` evolves strictly inside `H_ambient`, any `E_mix < E_0(H_ambient)` is a non-variational spectral artifact and is NEVER claimed as a variational bound or out-of-ambient correlation.
3. **Finite-Shot Variance Disclosure (`||(H - E_ref)Phi_ref||_1`):** Variance-reduced residual L1 norms range from **`11.72–30.82 Eh`** (`11.72–15.74 Eh` at `ref_K=200`), implying single-shot residual std `~12–16 Eh` (requiring `~10^8` naive shots or grouped/shadow measurement for `1 mEh` statistical precision).

## 6. Complete Resource Ledger (Gate 6)

- **Real QPU Submissions:** **`0`** (strictly enforced by `assert_emulator_only` & `tests/test_n2_swarm_circuits.py`).
- **Quantinuum `Helios-2SC` Syntax Checks:** `8/8` PASSED (`0.00 HQC`).
- **Quantinuum `Helios-2E` Emulator (`precision=64`):** `12/12` COMPLETED, **`1,600` total shots** (`1,500/1,500` `100%` valid noiseless + `84/100` `84%` valid `QSystemErrorModel`), **`949.28 HQC`** total.
- **Classical Basis Prep (SMU NUMA 2, 4t, `M=250` NO + 4c D2h-COO):** `1.10A` (`NO 156.8s` + `COO 16.03s`), `1.50A` (`NO 176.5s` + `COO 9.13s`), `2.00A` (`NO 130.4s` + `COO 4.35s`), `3.00A` (`NO 141.6s` + `COO 3.03s`).
- **Classical Solvers & Replay (SMU NUMA 2, 4t):** 4-anchor final driver pass `wall = 3820.5s` (`peak_rss = 4.715 GiB`, after `04e647f` spin-flip-symmetric exact-preconditioned Davidson upgrade; prior `1.10/1.50 Å` passes cached cleanly); 72-pt Mixed Estimator `wall = 248.9s` (`peak_rss = 0.437 GiB`); 8-state independent fresh replay `wall = 166.9s` (`peak_rss = 0.946 GiB`).
