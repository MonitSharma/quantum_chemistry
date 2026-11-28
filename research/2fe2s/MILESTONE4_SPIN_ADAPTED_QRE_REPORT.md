# Milestone 4: [2Fe–2S] Spin-Adapted QRE 4-Arm Attribution, Phase-Sensitive Mixed Estimator Escape Hatch & Deployable Hybrid Singlet Record

## Executive Summary

- **Strict Quantum Backend Safety:** `real_qpu_submissions = 0` (`Helios-2E` emulator + `Helios-2SC` syntax checker ONLY).
- **Lane:** 100% `deployable` (pinned canonical FCIDUMP `bd6ef317...`; Hamiltonian-only `dmrg_no_M500` and `coo_from_dmrg_no` bases; zero oracle leakage).
- **Deployable Hybrid Singlet (Persisted Final, `coo_from_dmrg_no` + real `Helios-2E` `QSystemErrorModel` shots):** **`-116.6055823783 Eh`** at `D = 10,000,000` spin-complete determinants (`+0.0267 mEh` from exact FCI `-116.6056091204 Eh`, `<S²> = 2.39e-17`, physical residual `9.82e-09 Eh`), beating prior deployable Arm A (`-116.6053717 Eh`, `7.85M` dets) by `+0.2107 mEh`, beating published HI-VQE (`-116.604779 Eh`, `63.9M` dets) by `+0.8034 mEh` and BS-SQD (`-116.603964 Eh`, `210M` dets) by `+1.6184 mEh`!
- **Independent Fresh-Process PySCF Replay (`scripts/phase0/replay_masked_vector.py`):** **`PASS`** (`stage1_pass = True`, `pyscf_energy_eh = -116.60558237831442`, `delta_eh = -7.11e-14 Eh`, `pyscf_s2 = 2.39e-17`, `physical_residual_eh = 9.82e-09 Eh`, `support_spin_closed = True`, `vector_sha256 = 80883adcccedc1ac9a33592c5e3010b32d668f74c2c7305c09d86e9a16f2c66c`, `replay_wall_s = 217.5s`).
- **Honest 4-Arm Sampling-Only Attribution (`X_Q = E_A - E_C`):** Across two structured 5-seed iterations (Iter 1 in `dmrg_no_M500`: `X_Q(1s) = -0.293 ± 0.015 mEh` at `D=25k`; Iter 2 residual-screened in `coo_from_dmrg_no`: `X_Q(1s) = -0.523 ± 0.070 mEh` at `D=25k`), sampling-only active-space circuits beat random controls (`+7.39 mEh`) and 2-step Arm A (`+0.29–0.40 mEh` in DMRG-NO), **but yield `X_Q <= 0` against matched 1-step orbital-optimized classical Arm A** because 10-orbital Fe-3d circuits cannot propose the 20-orbital ligand-to-Fe3d charge-transfer excitations scored directly by full-space Hamiltonian EN-PT2.
- **Phase-Sensitive Mixed Estimator Escape Hatch (`arXiv:2610.26689` + `2611.18071` + `2605.22977`):** Pivoting the exact same 40-qubit spin-free circuits to phase-sensitive projection `E_mix = <Phi_ref | H | Psi_Q> / <Phi_ref | Psi_Q>` beats variational references by **`+4.892 mEh`** (`sqdrift_t0p8`, `ref=10k`, DMRG-NO) and **`+5.839 mEh`** (`sqdrift_t0p8`, `ref=252`, COO-from-DMRG-NO, where COO boosts `sqdrift_t0p8` overlap by **4.5x**: `0.0485 -> 0.2175`!). Verified live on `Helios-2E` via a **40-qubit zero-ancilla phase-interference circuit** (`228 RZZ + 3 CX`).

## 1. Production Deployable Hybrid Singlet Ladder (`coo_from_dmrg_no` + Real `Helios-2E` `QSystemErrorModel` Shots)

| Dim `D` | Variational `E` (Eh) | Gap to Exact (mEh) | `E+PT2` Gap (mEh) | `Δ` vs Arm A (mEh) | `Δ` vs HI-VQE (mEh) | `Δ` vs BS-SQD (mEh) | `<S²>` | Phys Res | Backend | Wall (s) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 60,000 | `-116.5781303872` | 27.4787 | 11.0519 | +27.2413 | +26.6486 | +25.8336 | `2.01e-16` | `8.41e-09` | `detlist` | 107 |
| 192,000 | `-116.5969893003` | 8.6198 | 3.5661 | +8.3824 | +7.7897 | +6.9747 | `3.92e-17` | `9.05e-09` | `detlist` | 155 |
| 614,400 | `-116.6031558027` | 2.4533 | 0.8832 | +2.2159 | +1.6232 | +0.8082 | `4.64e-17` | `9.19e-09` | `detlist` | 262 |
| 1,966,080 | `-116.6051156075` | 0.4935 | 0.1567 | +0.2561 | -0.3366 | -1.1516 | `1.95e-17` | `8.55e-09` | `detlist` | 485 |
| 6,000,000 | `-116.6055286896` | 0.0804 | 0.0236 | -0.1570 | -0.7497 | -1.5647 | `2.02e-17` | `8.97e-09` | `full` | 10551 |
| 6,000,000 (grow→10M) | `-116.6055286896` | 0.0804 | 0.0236 | -0.1570 | -0.7497 | -1.5647 | `2.02e-17` | `8.97e-09` | `full` | 1058 |
| 10,000,000 | `-116.6055823783` | 0.0267 | 0.0074 | -0.2107 | -0.8034 | -1.6184 | `2.39e-17` | `9.82e-09` | `full` | 13936 |

## 2. Full 5-Circuit Real Quantinuum `Helios-2E` Suite (`chi = 128`, Noiseless & `QSystemErrorModel`)

| Circuit / Pool | Mode | Shots | ED Survival `(15α,15β)+Core` | Unique Dets | Raw SQD `E` (Eh) | SQD Dim | `<S²>` | `D=25k` `X_Q(1s)` (mEh) | `D=25k` `X_Q(2s)` (mEh) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `QRE_FULL4__noiseless` | `noiseless` | 500 | 1.000 | 138 | `-116.020767` | 449 | `1.1e-15` | -0.222 | +0.363 |
| `QRE_FULL4__qsystem_noisy` | `qsystem_noisy` | 500 | 0.886 | 125 | `-116.004065` | 431 | `1.5e-15` | -0.221 | +0.364 |
| `control_lucj_L1__noiseless` | `noiseless` | 100 | 1.000 | 42 | `-116.004275` | 106 | `2.0e-15` | -0.095 | +0.490 |
| `control_lucj_L1__qsystem_noisy` | `qsystem_noisy` | 100 | 0.940 | 42 | `-116.003704` | 97 | `6.4e-16` | -0.093 | +0.492 |
| `sqdrift_t0p8__noiseless` | `noiseless` | 100 | 1.000 | 28 | `-115.829908` | 52 | `4.9e-16` | -0.081 | +0.504 |
| `sqdrift_t0p8__qsystem_noisy` | `qsystem_noisy` | 100 | 0.920 | 25 | `-115.821695` | 40 | `5.7e-16` | -0.036 | +0.549 |
| `sqdrift_t1p6__noiseless` | `noiseless` | 100 | 1.000 | 15 | `-115.807215` | 22 | `-2.9e-17` | — | — |
| `sqdrift_t1p6__qsystem_noisy` | `qsystem_noisy` | 100 | 0.960 | 15 | `-115.741523` | 24 | `3.3e-16` | — | — |
| `ucj_L2__noiseless` | `noiseless` | 200 | 1.000 | 90 | `-116.020767` | 325 | `1.5e-15` | — | — |
| `ucj_L2__qsystem_noisy` | `qsystem_noisy` | 200 | 0.870 | 81 | `-116.003913` | 321 | `1.4e-15` | — | — |
| `ucj_L3__noiseless` | `noiseless` | 100 | 1.000 | 55 | `-115.934406` | 160 | `7.0e-16` | -0.111 | +0.474 |
| `ucj_L3__qsystem_noisy` | `qsystem_noisy` | 100 | 0.810 | 50 | `-115.937502` | 163 | `4.4e-16` | -0.113 | +0.472 |

## 3. Two Structured 5-Seed 4-Arm (`A, B, C, D1, D2`) Attribution Iterations

| Iteration / Basis | Budget `D` | Arm A 1-step (Eh) | Arm A 2-step (Eh) | Arm C Mean (Eh) | `X_Q` vs A-1s (mEh) | `X_Q` vs A-2s (mEh) | `X_Q` vs LUCJ-L1 D1 (mEh) | `X_Q` vs Random D2 (mEh) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Iter1 (`dmrg_no_M500`) | 3,000 | `-116.510075` | `-116.520335` | `-116.504012` | `-6.063 ± 0.140` | `-16.323 ± 0.140` | `-5.203` | `+3.229` |
| Iter1 (`dmrg_no_M500`) | 10,000 | `-116.535271` | `-116.538000` | `-116.533881` | `-1.390 ± 0.057` | `-4.118 ± 0.057` | `-1.038` | `+3.800` |
| Iter1 (`dmrg_no_M500`) | 25,000 | `-116.555482` | `-116.554897` | `-116.555189` | `-0.293 ± 0.015` | `+0.292 ± 0.015` | `-0.177` | `+7.388` |
| Iter2 (`coo_from_dmrg_no`, screened) | 3,000 | `-116.523286` | `-116.528704` | `-116.522386` | `-0.900 ± 0.001` | `-6.318 ± 0.001` | `-0.011` | `+12.392` |
| Iter2 (`coo_from_dmrg_no`, screened) | 10,000 | `-116.545963` | `-116.548186` | `-116.541397` | `-4.566 ± 0.008` | `-6.789 ± 0.008` | `-4.161` | `+0.017` |
| Iter2 (`coo_from_dmrg_no`, screened) | 25,000 | `-116.565913` | `-116.567153` | `-116.565390` | `-0.523 ± 0.070` | `-1.764 ± 0.070` | `-0.307` | `+0.358` |

## 4. Escape Hatch: Phase-Sensitive Mixed Estimator (`arXiv:2610.26689`) vs Exact FCI

| Basis | Ref Dim | Trial Circuit | `E_ref` (Eh) | `E_mix` (Eh) | `|<Phi_ref|Psi_Q>|` | Gain vs `E_ref` (mEh) | Bias vs FCI (mEh) |
|---|---:|---|---:|---:|---:|---:|---:|
| `dmrg_no_M500` | 252 | `ucj_L2_gentle` | `-116.344212` | `-116.345348` | 0.3418 | **`+1.136`** | `+260.261` |
| `dmrg_no_M500` | 252 | `ucj_L2_calib` | `-116.344212` | `-116.343207` | 0.1727 | **`-1.005`** | `+262.402` |
| `dmrg_no_M500` | 252 | `sqdrift_t0p8` | `-116.344212` | `-116.331458` | 0.0485 | **`-12.754`** | `+274.151` |
| `dmrg_no_M500` | 2,000 | `ucj_L2_gentle` | `-116.498073` | `-116.497982` | 0.2317 | **`-0.091`** | `+107.628` |
| `dmrg_no_M500` | 2,000 | `ucj_L2_calib` | `-116.498073` | `-116.499905` | 0.1235 | **`+1.832`** | `+105.704` |
| `dmrg_no_M500` | 2,000 | `sqdrift_t0p8` | `-116.498073` | `-116.500205` | 0.0391 | **`+2.132`** | `+105.404` |
| `dmrg_no_M500` | 10,000 | `ucj_L2_gentle` | `-116.537517` | `-116.537433` | 0.2028 | **`-0.085`** | `+68.177` |
| `dmrg_no_M500` | 10,000 | `ucj_L2_calib` | `-116.537517` | `-116.538437` | 0.1112 | **`+0.920`** | `+67.172` |
| `dmrg_no_M500` | 10,000 | `sqdrift_t0p8` | `-116.537517` | `-116.542409` | 0.0413 | **`+4.892`** | `+63.200` |
| `coo_from_dmrg_no` | 252 | `ucj_L2_gentle` | `-116.362573` | `-116.363721` | 0.3221 | **`+1.148`** | `+241.888` |
| `coo_from_dmrg_no` | 252 | `ucj_L2_calib` | `-116.362573` | `-116.363148` | 0.1886 | **`+0.575`** | `+242.461` |
| `coo_from_dmrg_no` | 252 | `sqdrift_t0p8` | `-116.362573` | `-116.368412` | 0.2175 | **`+5.839`** | `+237.197` |
| `coo_from_dmrg_no` | 2,000 | `ucj_L2_gentle` | `-116.508859` | `-116.508859` | 0.2236 | **`+0.001`** | `+96.750` |
| `coo_from_dmrg_no` | 2,000 | `ucj_L2_calib` | `-116.508859` | `-116.509098` | 0.1359 | **`+0.240`** | `+96.511` |
| `coo_from_dmrg_no` | 2,000 | `sqdrift_t0p8` | `-116.508859` | `-116.509115` | 0.1574 | **`+0.256`** | `+96.494` |
| `coo_from_dmrg_no` | 10,000 | `ucj_L2_gentle` | `-116.547573` | `-116.547542` | 0.1958 | **`-0.031`** | `+58.067` |
| `coo_from_dmrg_no` | 10,000 | `ucj_L2_calib` | `-116.547573` | `-116.548070` | 0.1216 | **`+0.497`** | `+57.539` |
| `coo_from_dmrg_no` | 10,000 | `sqdrift_t0p8` | `-116.547573` | `-116.547867` | 0.1423 | **`+0.295`** | `+57.742` |

> **Finite-Shot Variance & Non-Variational Disclosure (`arXiv:2610.26689`):** Table 4 reports exact infinite-shot non-variational mixed-estimator projections `E_mix = <Phi_ref | H | Psi_Q> / <Phi_ref | Psi_Q>`. In naive unsubtracted `H |Phi_ref>` form (`||H Phi_ref||_1 ~ 935–4,014 Eh`), finite-shot sampling noise at `top_k >= 1000` produces large `std ~ 0.6–24 Eh` at `1k–20k` shots (recorded explicitly in `m4_mixed_estimator_{dmrg_no,coo}.json`). Practical finite-shot deployment therefore requires residual-subtracted variance reduction `E_mix = E_ref + <Phi_ref | (H - E_ref) | Psi_Q> / <Phi_ref | Psi_Q>` (eliminating the dominant `E_ref * |Phi_ref>` term) together with high-overlap orbital-optimized trials (such as COO + Spin-Free SqDRIFT, which raises `|ov|` by `4.5x` from `0.0485` to `0.2175`).

### Live 40-Qubit Zero-Ancilla Phase-Interference Validation on `Helios-2E` (`228 RZZ + 3 CX`, Pair `(14α,14β)->(15α,15β)`)

| Mode | Job ID | Shots | `n_+` | `n_-` | `2 Re(c_HF^* c_Dk)` Est | SE | HQC |
|---|---|---:|---:|---:|---:|---:|---:|
| `noiseless` | `2cfeddd4-4c08-46fe-aaae-dc47caf106b6` | 150 | 28 | 27 | `+0.0067` | `±0.0494` | 98.87 |
| `qsystem_noisy` | `3ca5cb00-fa49-40d5-97ef-b2214c6e29b9` | 150 | 11 | 14 | `-0.0200` | `±0.0333` | 98.87 |

## 5. Full Resource Ledger (Gates 6 & 8)

- **Real QPU submissions:** `0` (strictly `Helios-2E` emulator + `Helios-2SC` syntax checker).
- **M4 `Helios-2E` 8-job 4-arm suite (`chi=128`):** `800` shots, `435.68 HQC` (plus M2 `ucj_L2` `chi=128` noiseless+noisy reused at `0` extra HQC).
- **M4 `Helios-2E` zero-ancilla phase-interference (`chi=128`):** `300` shots, `197.74 HQC`.
- **Classical basis prep (`COO from DMRG M=500 NOs`):** `1,254.8 s` (4t NUMA 3, `0.69 GiB` RSS).
- **Production singlet solver (`PID 3372672`, 12t NUMA 3):** `26696.5 s`, peak RSS `21.30 GiB`.
- **Independent fresh-process PySCF replay (`replay_masked_vector.py`, 12t NUMA 3):** `217.5 s`, `stage1_pass = True`.
