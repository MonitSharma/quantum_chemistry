# `[4Fe-4S]` 72q Spin-Projected Selected CI — QAT Submission Packet

**Generated (UTC):** 2026-12-25T18:41:12.861900+00:00  
**System:** `[4Fe-4S]` (`36` spatial orbitals, `27α + 27β = 54` electrons, `72` qubits, `S = 0` singlet target)  
**Real QPU Spend:** `337.20 HQC` (Dec 24, 2026 `Helios-1` job `baec4515-c7f4-4959-838a-9391c104fcc6`). **Zero new real `Helios-1` HQC spent on Dec 25** (permanent cumulative cap `5,073.44 HQC`).

> **Scientific Integrity & Scope Statement**  
> - **Primary variational bound (unprojected `E`):** Reported separately from the **companion spin-projected Rayleigh quotient (`E_P = <Ψ|H P_{S=0}|Ψ> / <Ψ|P_{S=0}|Ψ>`)**. Both are strict upper bounds on the exact `S=0` ground-state energy (exact independent verification `< 1e-8 Eh`).  
> - **No quantum advantage claim:** The 72q circuit evolves `α` and `β` registers independently (classically simulable). Orbitals and circuit angles originate from classical selected CI (zero DMRG input). Classical `all-strings` SCI (`-327.236415 / -327.239622 Eh`) and SU(2) DMRG (`-327.24004449 Eh`) remain strictly lower.

## 1. Headline Results (12.0M Determinants, Zero DMRG Input)

| Pool (12.0M dets) | Unprojected `E` (Eh) [QAT Primary] | Projected `E_P` (Eh) [Companion] | Singlet `w = <Ψ\|P₀\|Ψ>` | Unproj. `<S²>` | `\|dE\|` (Eh) | `\|dE_P\|` (Eh) | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---:|---:|---|
| **Helios-1 (384 valid shots)** | **-327.235484** | **-327.238695** | 0.127938 | 6.8784 | 1.42e-12 | 5.17e-10 | `cfa10c7e98d8…` |
| Shuffled controls mean (`n=10`) | -327.234988 ± 0.000169 | -327.238209 ± 0.000153 | — | — | — | — | see §3 |
| Shuffled controls lowest (`n=10`) | -327.235222 | -327.238431 | — | — | — | — | see §3 |
| One reference det (`1-det`, no shots) | -327.234467 | -327.237671 | 0.126743 | 6.9513 | 1.02e-12 | 2.16e-10 | `73208ba979d9…` |
| All strings (no shots, classical) | -327.236415 | -327.239622 | 0.128868 | 6.8201 | 1.76e-12 | 3.47e-10 | `1a2cfa48380f…` |

**Comparison to Published & Internal References:**

| Reference | `E` (Eh) | `E_P` (Eh) | Helios-1 12M Delta (mEh) |
|---|---:|---:|---:|
| IBM/RIKEN SQD (`ibm_kingston`, `3e10` dets) | `-327.235076` | — | **`-0.408` mEh** (`E`) |
| PrOSCI (`ibm_phoenix`, `3M` dets, `10M` shots) | `-327.23341` | `-327.23686` | **`-1.835` mEh** (`E_P`) |
| IBM/RIKEN SU(2) DMRG (`D=4000`, classical) | `-327.239395` | `-327.239395` | `+0.700` mEh (`E_P`) |
| Our SU(2) DMRG (`M=3000`, `12_34`, classical) | `-327.240044` | `-327.240044` | `+1.350` mEh (`E_P`) |
| PrOSCI all-strings (`4.8e7` dets, classical) | — | `-327.24175` | `+3.055` mEh (`E_P`) |

**Matched-shuffle statistical summary (`n = 10` orbital-frequency-preserving shuffles):**
- **Unprojected `E`:** Helios-1 beats **`10/10`** shuffles; exact one-sided rank `p = 0.0909`; `z = -2.94` vs shuffle distribution (mean-gap `z = 9.30`); mean gap `+0.496 mEh` (bootstrap 95% CI: `[0.402, 0.599] mEh`). Shuffles beating IBM/RIKEN SQD `-327.235076`: `4/10`.
- **Projected `E_P`:** Helios-1 beats **`10/10`** shuffles; exact one-sided rank `p = 0.0909`; `z = -3.18` vs shuffle distribution (mean-gap `z = 10.06`); mean gap `+0.485 mEh` (bootstrap 95% CI: `[0.400, 0.578] mEh`). Shuffles beating PrOSCI `-327.23686`: `10/10`.

## 2. Real `Helios-1` Hardware Provenance (Zero New HQC)

- **Job ID:** `baec4515-c7f4-4959-838a-9391c104fcc6` (`device=Helios-1`, `real_hardware=true`, UTC `2026-12-24T07:34:02.157716+00:00` → `2026-12-24 07:40:47.538391+00:00`)
- **Exact Cost:** `337.2000 HQC` (`500` shots requested, `384` valid = `76.8%`, `0.878 HQC/usable shot`)
- **Circuit:** `72` qubits, `188` 2Q gates, `depth=64`, `depth_2q=22`
- **Readout Dedup:** chunk sizes `[306, 194]`, `1` repeated chunk-boundary shot-0 dropped → exact `500` shots.
- **Digests:** circuit `875197332d7949fc924e7991c8fb0c5c0807ab5c591060e77335d70dcbdf059b`, compiled `72eaa2e4739964a1e9ae3cb0f05e545b2fb32c9a780dca786aab812bf2e49cad`, QIR bitcode `000ee5dde6ee067aaa75fa9dd9cafaf969b9d405b9be3ac08da8f33038278f1c`
- **Shot Validation (`check_helios1_500.json`):** `PASS=True`, `occ_corr α=0.9989 / β=0.9990`, `in_ideal_support α=1.000 / β=1.000`.

## 3. All 10 Matched Orbital-Frequency-Preserving Shuffles (12.0M dets)

| Shuffle | `E` (Eh) | `E_P` (Eh) | `w` | `<S²>` | `n_conf` | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---:|---|
| shuf0 (seed=20261224, g12M_shuffled) | -327.235026 | -327.238238 | 0.127161 | 6.9259 | 7319407 | `7215fafb8e5c…` |
| shuf1 (shuf12M_1) | -327.234792 | -327.238041 | 0.126318 | 6.9837 | 7335584 | `76ed6b1eee0c…` |
| shuf2 (shuf12M_2) | -327.234877 | -327.238109 | 0.126350 | 6.9814 | 7335724 | `320f05a29e8b…` |
| shuf3 (shuf12M_3) | -327.235222 | -327.238431 | 0.127513 | 6.9041 | 7305247 | `09c1bdd90b6e…` |
| shuf4 (shuf12M_4) | -327.235069 | -327.238274 | 0.127243 | 6.9203 | 7318883 | `68c85c99e99d…` |
| shuf5 (seed=2026122505, shuf12M_5) | -327.234914 | -327.238145 | 0.126456 | 6.9733 | 7335718 | `0eeacd80f8ce…` |
| shuf6 (seed=2026122506, shuf12M_6) | -327.234675 | -327.237924 | 0.125996 | 7.0052 | 7340438 | `0db103209de9…` |
| shuf7 (seed=2026122507, shuf12M_7) | -327.235130 | -327.238338 | 0.127244 | 6.9203 | 7323740 | `1f73f398db58…` |
| shuf8 (seed=2026122508, shuf12M_8) | -327.235091 | -327.238301 | 0.127439 | 6.9086 | 7308079 | `a34511b8a076…` |
| shuf9 (seed=2026122509, shuf12M_9) | -327.235079 | -327.238291 | 0.127247 | 6.9198 | 7314397 | `21b29349112f…` |

## 4. Independent Full Projection Verification — 3.0M Determinant States

| State (3.0M) | `E` (Eh) | `E_P` (Eh) | `w` | `<S²>` | `dE_P` (Eh) | `wall_s` | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---:|---:|---|
| `er3M_circ` | -327.232991 | -327.236313 | 0.119497 | 7.4357 | -4.37e-11 | 200.8 | `d3acbf2aad8e…` |
| `er3M_emu500_valid` | -327.232697 | -327.236018 | 0.119450 | 7.4392 | -1.16e-11 | 204.2 | `b8aac936977a…` |
| `er3M_full` | -327.233320 | -327.236642 | 0.119749 | 7.4182 | -2.21e-11 | 237.2 | `cf2e744870c5…` |
| `er3M_helios1_500_shuffled` | -327.232410 | -327.235720 | 0.119231 | 7.4544 | +4.19e-11 | 176.7 | `d11ad6eb6c0e…` |
| `er3M_helios1_500_valid` | -327.232763 | -327.236080 | 0.119478 | 7.4372 | -1.49e-11 | 213.3 | `7596a20b925d…` |
| `er3M_refSD` | -327.231965 | -327.235266 | 0.119043 | 7.4668 | -4.31e-11 | 195.6 | `dc4551cc1f9b…` |
| `er3M_rough1050v` | -327.232984 | -327.236305 | 0.119493 | 7.4360 | -7.90e-12 | 195.8 | `e5e52103c53f…` |
| `shuf3M_1` | -327.232229 | -327.235552 | 0.119150 | 7.4610 | — | 180.3 | `1d2450afd7f1…` |
| `shuf3M_2` | -327.232314 | -327.235625 | 0.119072 | 7.4667 | — | 192.3 | `12125055673a…` |
| `shuf3M_3` | -327.232557 | -327.235868 | 0.119361 | 7.4453 | — | 202.8 | `4b289f3981d3…` |
| `shuf3M_4` | -327.232452 | -327.235758 | 0.119238 | 7.4537 | — | 194.0 | `50475837e3af…` |
| `top3M_384` | -327.232926 | -327.236246 | 0.119486 | 7.4366 | — | 221.9 | `68c6216ccef4…` |
| `top3M_770` | -327.232951 | -327.236272 | 0.119500 | 7.4356 | — | 213.6 | `f86429ca9df6…` |

## 5. Offline Scaling Stretch (20.0M Determinants, Matrix-Free, 0 New HQC)

*Warm-started directly from the verified `12.0M` checkpoints using symmetric hoisted `float64` matrix-free Davidson (`libspsci_mf.so`, `<= 9.2 GiB` peak RSS vs `~320 GiB` stored), exact same Dec 24 `Helios-1` `384` valid shots, zero DMRG input. All 6 states independently verified by `check_projection.py` (`<= 1.64 GiB` RSS, `|dE| <= 4.04e-12 Eh`).*

| State (`20.0M`) | `E` (Eh) [QAT Primary] | `E_P` (Eh) [Companion] | `w` | `<S²>` | `\|dE\|` (Eh) | `E` vs Helios-1 (mEh) | `E_P` vs Helios-1 (mEh) | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `g20M_full` | -327.237290 | -327.240420 | 0.133414 | 6.5489 | 4.04e-12 | -1.079 | -1.065 | `1fdfd366e103…` |
| `g20M_helios1` | -327.236211 | -327.239355 | 0.132049 | 6.6299 | 9.66e-13 | +0.000 | +0.000 | `4aee51b2ab14…` |
| `g20M_shuf0` | -327.235714 | -327.238868 | 0.130800 | 6.7020 | 1.25e-12 | +0.497 | +0.487 | `0712f07401ad…` |
| `g20M_shuf2` | -327.235542 | -327.238727 | 0.129547 | 6.7840 | 1.08e-12 | +0.669 | +0.628 | `8bd0c38c310c…` |
| `g20M_shuf1` | -327.235457 | -327.238664 | 0.129405 | 6.7933 | 3.98e-13 | +0.754 | +0.691 | `09e6c2894c79…` |
| `g20M_refSD` | -327.235118 | -327.238266 | 0.130297 | 6.7313 | 2.84e-13 | +1.093 | +1.089 | `bccd28f04090…` |

**`20.0M` Reference & Widening Summary:**
- **Helios-1 `20M` vs IBM/RIKEN SQD (`-327.235076`, `E`):** **`-1.135` mEh** (2.8× wider than `12M`'s `-0.408 mEh`).
- **Helios-1 `20M` vs PrOSCI `3M` (`-327.23686`, `E_P`):** **`-2.495` mEh** (1.36× wider than `12M`'s `-1.835 mEh`).
- **Helios-1 `20M` vs IBM/RIKEN `D=4000` SU(2) DMRG (`-327.239395`, `E_P`):** **`+0.040` mEh** (`+40 µEh`!).
- **Helios-1 `20M` vs our `M=3000` SU(2) DMRG (`-327.240044`, `E_P`):** **`+0.690` mEh**.
- **Helios-1 `20M` vs `1-det` (`refSD`):** **`-1.093` mEh (`E`) / `-1.089` mEh (`E_P`)** (wider than `12M`'s `-1.016 / -1.024 mEh`).
- **Helios-1 `20M` vs 3 matched shuffles (`shuf0..2`):** beats **`3/3` (`E`) / `3/3` (`E_P`)**, mean gap **`+0.640` mEh (`E`) / `+0.602` mEh (`E_P`)**.
- **Classical `all-strings` `20M` (`g20M_full`, NO quantum samples):** **`E_P = -327.240420 Eh`**, **`-1.025` mEh** below IBM/RIKEN `D=4000` DMRG and **`-0.375` mEh** below our `M=3000` SU(2) DMRG! *(Confirms zero quantum advantage claim: `3/3` shuffles also beat IBM/RIKEN `E` and PrOSCI `3M` `E_P` at `20.0M`.)*

## 6. `[[74,72,2]]` Error-Detection Diagnostic Summary (Emulator Only, 0 Real HQC)

- Full report: `research/4fe4s/hybrid/ICEBERG_74_72_2_XCHECK_DIAGNOSIS.md` (audited `PASS_WITH_MINOR_NOTES` in `results/audits/4fe4s_iceberg_74_72_2_diag_CERT.json`).
- Default `Helios-1E` (`QSystemErrorModel`): systematic X-check inversion (`P(X|gczn) = 13/52 = 25.0%`, binomial `p = 0.00041` vs 50%).
- `smoke_no_coh` (`Helios-1E`, `coherent_dephasing=False`, `n_gates=0`, `16.184 HQC`): `passed_X = 16/20 (80%)`, `P(X|gczn) = 7/9 (77.8%, p = 0.0040)`. Bare 72q SPSCI (`0.878 HQC/usable`) remains strictly preferred over the current `[[74,72,2]]` encoding (`1.625×` HQC overhead makes raw valid-shot cost break-even algebraically impossible at `76.8%` bare valid rate).

**`SelenePlus` (`HeliosRuntime`, `0.0 HQC` — NOT `Helios-1E` or real `Helios-1`) Follow-Up Ablations:**

| Tag | Error Model | Shots | `ghz` | `cat` | `X` | `Z` | `P(X\|gczn)` | Usable | Cost (HQC) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sp_smoke_nocoh_10` | `HeliosCustomErrorModel({'coherent_dephasing': False})` | 10 | 8 | 10 | 6 | 8 | 71.4% | 5/10 | 0.0 |
| `sp_smoke_qsys_10` | `QSystemErrorModel` | 10 | 6 | 10 | 7 | 6 | 80.0% | 4/10 | 0.0 |
