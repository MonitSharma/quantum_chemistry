# N₂ cc-pVDZ CAS(14e,28o): Milestone 2 — High-M SU(2) DMRG Classical Record Campaign

**Date:** 2026-11-28  
**Owner:** `n2` (Swarm Campaign)  
**Campaign Scripts:** `scripts/n2_swarm/n2_high_m_campaign.py`, `scripts/n2_swarm/launch_high_m_geom.sh`, `scripts/n2_swarm/update_m2_report.py`  
**Compact Receipts:** `results/n2_swarm/high_m/R*/{progress.json,replay.json,convergence_bounds_gate5.json}`  
**Retained MPS Checkpoints (SMU):** `/home/hclau/swarm_runs/n2/m2_high_m/R*/scratch/` (source Oct-6 checkpoints untouched)  
**Quantum Hardware / Emulator:** **`0` HQC, `0` real QPU submissions** (purely classical SU(2) DMRG).

## 1. Completed & Fresh-Process Replayed High-M Summary

| R (Å) | Top `M` | Fresh Replayed Energy (Eh) | `Δ` vs QAT HCI (µEh) | `Δ` vs QAT HI-VQE (µEh) | `Δ` vs Oct-6 Baseline (µEh) | Replay `|ΔE|` (Eh) | `<S^2>` | Gate-1 `max|Δg2|` (Eh) | Peak RSS (GiB) | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0.80 | 5000 | **`-108.6659708433`** | **-9.5** | **-64.7** | -0.6 | `4.26e-14` | `9.98e-17` | `1.78e-15` | 38.63 | **VALIDATED (replayed)** |
| 0.90 | 5000 | **`-109.0626141866`** | **-13.8** | **-80.5** | -0.8 | `1.28e-13` | `7.04e-17` | `8.88e-16` | 72.61 | **VALIDATED (replayed)** |
| 1.00 | 5000 | **`-109.2323905507`** | **-14.9** | **-134.7** | -1.4 | `1.42e-13` | `2.12e-16` | `2.66e-15` | 53.74 | **VALIDATED (replayed)** |
| 1.10 | 6000 | **`-109.2811359973`** | **-13.8** | **-90.9** | -4.2 | `1.14e-13` | `2.20e-16` | `3.44e-13` | 50.87 | **VALIDATED (replayed)** |
| 1.20 | 6000 | **`-109.2685851421`** | **-10.5** | **-101.5** | -4.8 | `0.00e+00` | `2.34e-16` | `6.29e-13` | 51.04 | **VALIDATED (replayed)** |
| 1.50 | 6000 | **`-109.1285658446`** | **-18.8** | **-145.6** | -3.0 | `0.00e+00` | `4.16e-16` | `1.22e-13` | 52.75 | **VALIDATED (replayed)** |
| 2.00 | 6000 | **`-108.9852039094`** | **-15.2** | **-223.5** | -14.6 | `1.28e-13` | `6.71e-16` | `1.55e-14` | 47.85 | **VALIDATED (replayed)** |
| 2.50 | 6000 | **`-108.9642137349`** | **-14.6** | **-184.4** | -6.4 | `1.28e-13` | `-5.05e-16` | `1.29e-14` | 48.80 | **VALIDATED (replayed)** |
| 3.00 | 6000 | **`-108.9615097473`** | **-13.5** | **-281.0** | -4.6 | `1.42e-13` | `-5.45e-16` | `2.11e-15` | 57.71 | **VALIDATED (replayed)** |

## 2. Detailed Verification: `R = 0.80 Å` (`M = 5000`, mode=`qat-direct`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=5000`)** | **`-108.6659708433 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=5000`) | `-108.6659708433 Eh` | `delta_eh = -4.26e-14 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-108.6659613 Eh`)** | **`-9.5 µEh`** | Was `-9.0 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-108.6659061 Eh`)** | **`-64.7 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `9.98e-17` / `0.999999999999999` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `1.11e-15`, `3.55e-15`, `1.78e-15`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `c2ab2fe9fd662d6d1c1991e941ca7ff5a3c83748aab79c3a590ef51a489a98c3` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `2c79b5afa08a26be54af0258910b76e357f959a0ef6ed92e111fbd3a0255c4bf` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 3, 10t, `stack=48 GiB`) | Wall `3664s` (`1.02h`), Peak RSS `38.63 GiB` (replay `4.43 GiB`, `172s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 0.80 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-108.6659181088` | `3.41e-07` | 92 | 4.2 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-108.6659627308` | `6.71e-08` | 335 | 13.7 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-108.6659686907` | `1.84e-08` | 719 | 30.3 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-108.6659703426` | `6.51e-09` | 1,717 | 52.9 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-108.6659707837` | `2.96e-17`\* | 2,049 | 38.6 | 1-site + ME (zero-noise tail) |
| `M=5000` polish | 5 | `-108.6659708433` | `3.67e-17`\* | 1,444 | 38.6 | Tail spread `3.16e-08 Eh` |
| Fresh Replay | — | **`-108.6659708433`** | — | 172 | 4.4 | `Δ = -4.26e-14 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=4000 -> M=5000` step change: **`-0.44 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-108.6659712448 Eh` (`-0.40 µEh` vs replayed `M=5000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.09 µEh`): `-108.6659710807 Eh` (`-0.24 µEh` vs replayed `M=5000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 3. Detailed Verification: `R = 0.90 Å` (`M = 5000`, mode=`qat-direct`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=5000`)** | **`-109.0626141866 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=5000`) | `-109.0626141866 Eh` | `delta_eh = 1.28e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-109.0626004 Eh`)** | **`-13.8 µEh`** | Was `-13.0 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-109.0625337 Eh`)** | **`-80.5 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `7.04e-17` / `1.000000000000000` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `8.88e-16`, `8.88e-16`, `8.88e-16`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `ddb16b7935ca424452b25a69389e10380b4336a44b4c87c7425b352842b0cc14` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `5398970082a43f0e8da33b82e31ccf4fe433561e763d124efe9347d68ef679cf` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 3, 10t, `stack=48 GiB`) | Wall `8615s` (`2.39h`), Peak RSS `72.61 GiB` (replay `9.30 GiB`, `224s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 0.90 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-109.0625490928` | `7.33e-07` | 119 | 6.6 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-109.0626033031` | `1.41e-07` | 474 | 24.3 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-109.0626113964` | `4.16e-08` | 1,106 | 50.6 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-109.0626135929` | `1.75e-08` | 2,776 | 89.7 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-109.0626140986` | `1.22e-17`\* | 5,286 | 72.6 | 1-site + ME (zero-noise tail) |
| `M=5000` polish | 5 | `-109.0626141866` | `3.94e-17`\* | 3,105 | 72.6 | Tail spread `4.77e-08 Eh` |
| Fresh Replay | — | **`-109.0626141866`** | — | 224 | 9.3 | `Δ = 1.28e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=4000 -> M=5000` step change: **`-0.51 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-109.0626151899 Eh` (`-1.00 µEh` vs replayed `M=5000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.11 µEh`): `-109.0626149514 Eh` (`-0.76 µEh` vs replayed `M=5000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 4. Detailed Verification: `R = 1.00 Å` (`M = 5000`, mode=`qat-direct`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=5000`)** | **`-109.2323905507 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=5000`) | `-109.2323905507 Eh` | `delta_eh = 1.42e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-109.2323757 Eh`)** | **`-14.9 µEh`** | Was `-13.4 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-109.2322559 Eh`)** | **`-134.7 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `2.12e-16` / `1.000000000000001` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `7.40e-16`, `1.78e-15`, `2.66e-15`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `6f3ad188a19bed2ef1096df80fa2bd6897f295cc00cc3bb28ec07283d2ff7e03` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `ae3ede9129797dd506d6e74588d9700fda1a0f18a7aca75cd05c5ca82d6dee3e` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 3, 10t, `stack=48 GiB`) | Wall `3994s` (`1.11h`), Peak RSS `53.74 GiB` (replay `4.70 GiB`, `187s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 1.00 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-109.2322393177` | `5.44e-07` | 97 | 4.9 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-109.2323713039` | `1.52e-07` | 363 | 14.8 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-109.2323854888` | `5.40e-08` | 793 | 31.8 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-109.2323893677` | `2.47e-08` | 1,893 | 56.0 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-109.2323903943` | `1.68e-16`\* | 2,205 | 53.7 | 1-site + ME (zero-noise tail) |
| `M=5000` polish | 5 | `-109.2323905507` | `1.20e-17`\* | 1,601 | 53.7 | Tail spread `8.37e-08 Eh` |
| Fresh Replay | — | **`-109.2323905507`** | — | 187 | 4.7 | `Δ = 1.42e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=4000 -> M=5000` step change: **`-1.03 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-109.2323926474 Eh` (`-2.10 µEh` vs replayed `M=5000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.16 µEh`): `-109.2323930189 Eh` (`-2.47 µEh` vs replayed `M=5000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 5. Detailed Verification: `R = 1.10 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-109.2811359973 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-109.2811359973 Eh` | `delta_eh = -1.14e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-109.2811222 Eh`)** | **`-13.8 µEh`** | Was `-9.6 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-109.2810451 Eh`)** | **`-90.9 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `2.20e-16` / `0.999999999999998` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `6.66e-16`, `2.31e-13`, `3.44e-13`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `e7496ffef9b7d890cd1b496ff339125f8c0a9ef4743621ca1b63189cc1f0caf1` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `659226000e0a0aa904dd83876f1441f2b0d5aa319dbeffbc9eec3d21bfd3ac79` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `9037s` (`2.51h`), Peak RSS `50.87 GiB` (replay `6.43 GiB`, `219s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 1.10 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-109.2809593282` | `6.87e-07` | 100 | 4.0 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-109.2810998899` | `2.09e-07` | 346 | 13.6 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-109.2811249930` | `8.32e-08` | 747 | 29.9 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-109.2811322214` | `3.90e-08` | 1,810 | 53.4 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-109.2811343175` | `5.97e-17`\* | 2,015 | 42.7 | 1-site + ME (zero-noise tail) |
| `M=6000` | 6 | `-109.2811357893` | `1.92e-16`\* | 4,424 | 50.9 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-109.2811359973` | `4.88e-17`\* | 2,378 | 50.9 | Tail spread `1.10e-07 Eh` |
| Fresh Replay | — | **`-109.2811359973`** | — | 219 | 6.4 | `Δ = -1.14e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-1.47 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-109.2811385997 Eh` (`-2.60 µEh` vs replayed `M=6000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.72 µEh`): `-109.2811402463 Eh` (`-4.25 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 6. Detailed Verification: `R = 1.20 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-109.2685851421 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-109.2685851421 Eh` | `delta_eh = 0.00e+00 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-109.2685746 Eh`)** | **`-10.5 µEh`** | Was `-5.7 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-109.2684836 Eh`)** | **`-101.5 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `2.34e-16` / `1.000000000000000` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `7.77e-16`, `1.00e-13`, `6.29e-13`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `81dabcc34ae8be1492975d98e1adc18fef0f7122e1b8fb54db67cdfe0dff05b3` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `4f81cac335794bd70b2fe215b27322852c236ec48775d23f7082a511196dcd16` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `13349s` (`3.71h`), Peak RSS `51.04 GiB` (replay `6.35 GiB`, `258s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 1.20 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-109.2683915661` | `1.09e-06` | 100 | 4.1 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-109.2685440539` | `3.03e-07` | 356 | 14.4 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-109.2685721212` | `1.19e-07` | 760 | 31.1 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-109.2685808761` | `5.42e-08` | 1,853 | 54.5 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-109.2685832266` | `3.40e-17`\* | 3,598 | 42.6 | 1-site + ME (zero-noise tail) |
| `M=6000` | 6 | `-109.2685849095` | `4.66e-17`\* | 6,054 | 51.0 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-109.2685851421` | `2.86e-17`\* | 3,438 | 51.0 | Tail spread `1.23e-07 Eh` |
| Fresh Replay | — | **`-109.2685851421`** | — | 258 | 6.4 | `Δ = 0.00e+00 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-1.68 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-109.2685882519 Eh` (`-3.11 µEh` vs replayed `M=6000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.47 µEh`): `-109.2685892979 Eh` (`-4.16 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 7. Detailed Verification: `R = 1.50 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-109.1285658446 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-109.1285658446 Eh` | `delta_eh = 0.00e+00 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-109.1285470 Eh`)** | **`-18.8 µEh`** | Was `-15.9 µEh` at Oct-6 refined `M=5000` |
| **Margin vs QAT HI-VQE (`-109.1284202 Eh`)** | **`-145.6 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `4.16e-16` / `0.999999999999998` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `1.11e-15`, `3.20e-14`, `1.22e-13`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `947a5413ab8b223e680bfbe5fe139411b5a1d83324921cd1939fe188beec3516` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `1ed7918a92eb59b6920ba60fe0e4b58b4e3c26b64160af06b6aa9665803ed113` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `4621s` (`1.28h`), Peak RSS `52.75 GiB` (replay `7.08 GiB`, `172s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 1.50 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-109.1281647697` | `6.83e-06` | 95 | 4.3 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-109.1284908441` | `1.48e-06` | 328 | 14.7 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-109.1285438793` | `5.83e-07` | 724 | 31.9 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-109.1285587643` | `2.66e-07` | 1,760 | 57.3 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-109.1285643659` | `1.29e-07` | 2,094 | 87.1 | Inherited 2-site `dw` |
| `M=6000` | 6 | `-109.1285654886` | `8.37e-17`\* | 2,602 | 52.8 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-109.1285658446` | `8.28e-17`\* | 1,847 | 52.8 | Tail spread `1.88e-07 Eh` |
| Fresh Replay | — | **`-109.1285658446`** | — | 172 | 7.1 | `Δ = 0.00e+00 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..5000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-1.12 µEh`**
- Linear 2-site `M=4000..5000` (`dw -> 0`): `-109.1285696109 Eh` (`-3.77 µEh` vs replayed `M=6000`)
- Linear 2-site `M=3000..5000` (`dw -> 0`, max residual `0.38 µEh`): `-109.1285704897 Eh` (`-4.65 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 8. Detailed Verification: `R = 2.00 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-108.9852039094 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-108.9852039094 Eh` | `delta_eh = -1.28e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-108.9851887 Eh`)** | **`-15.2 µEh`** | Was `-0.6 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-108.9849804 Eh`)** | **`-223.5 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `6.71e-16` / `0.999999999999998` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `8.88e-16`, `6.75e-14`, `1.55e-14`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `946fa3c8aff867deb008cd3498c940fb23f582f9478c7101ba523a327114a00a` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `f0cb4932dfeb3fbab21004bb064f77a7d43b517eef056d54de631fc6ad9f1bf5` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `14993s` (`4.16h`), Peak RSS `47.85 GiB` (replay `6.50 GiB`, `271s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 2.00 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-108.9846338643` | `1.01e-05` | 90 | 4.3 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-108.9851036234` | `2.02e-06` | 316 | 14.5 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-108.9851724781` | `7.44e-07` | 714 | 31.1 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-108.9851934358` | `3.39e-07` | 1,727 | 54.2 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-108.9851985572` | `1.75e-16`\* | 4,006 | 37.3 | 1-site + ME (zero-noise tail) |
| `M=6000` | 8 | `-108.9852033627` | `1.14e-16`\* | 8,001 | 47.9 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-108.9852039094` | `1.74e-16`\* | 2,714 | 47.9 | Tail spread `3.01e-07 Eh` |
| Fresh Replay | — | **`-108.9852039094`** | — | 271 | 6.5 | `Δ = -1.28e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-4.81 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-108.9852109141 Eh` (`-7.00 µEh` vs replayed `M=6000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `0.43 µEh`): `-108.9852118783 Eh` (`-7.97 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 9. Detailed Verification: `R = 2.50 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-108.9642137349 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-108.9642137349 Eh` | `delta_eh = -1.28e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-108.9641991 Eh`)** | **`-14.6 µEh`** | Was `-8.3 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-108.9640293 Eh`)** | **`-184.4 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `-5.05e-16` / `0.999999999999999` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `1.33e-15`, `5.33e-14`, `1.29e-14`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `9efba9861849b58319f2001a43daaeae54533aa811faad5570b44c50745b7fea` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `cb1b5127679831a6803bc8cbabd0380257401c04b49fd371077804a5d55212c3` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `8960s` (`2.49h`), Peak RSS `48.80 GiB` (replay `6.52 GiB`, `213s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 2.50 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-108.9638426023` | `6.75e-06` | 96 | 4.1 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-108.9641542753` | `1.09e-06` | 319 | 14.0 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-108.9641977598` | `3.89e-07` | 686 | 30.7 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-108.9642091203` | `1.67e-07` | 1,658 | 54.3 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-108.9642112318` | `9.49e-17`\* | 2,482 | 36.4 | 1-site + ME (zero-noise tail) |
| `M=6000` | 6 | `-108.9642133638` | `1.18e-16`\* | 4,261 | 48.8 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-108.9642137349` | `1.32e-16`\* | 2,004 | 48.8 | Tail spread `1.92e-07 Eh` |
| Fresh Replay | — | **`-108.9642137349`** | — | 213 | 6.5 | `Δ = -1.28e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-2.13 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-108.9642176432 Eh` (`-3.91 µEh` vs replayed `M=6000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `1.14 µEh`): `-108.9642200198 Eh` (`-6.28 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## 10. Detailed Verification: `R = 3.00 Å` (`M = 6000`, mode=`continue`)

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-108.9615097473 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Energy (`M=6000`) | `-108.9615097473 Eh` | `delta_eh = -1.42e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-108.9614962 Eh`)** | **`-13.5 µEh`** | Was `-8.9 µEh` at Oct-6 `M=4000` |
| **Margin vs QAT HI-VQE (`-108.9612287 Eh`)** | **`-281.0 µEh`** | Deep variational benchmark |
| Exact Singlet `<S^2>` / Norm / `Tr(1-RDM)` | `-5.45e-16` / `0.999999999999999` / `14.000000000000` | **PASS** (Gate 4) |
| Gate-1 Fresh `U` Check (`orth`, `dh1`, `dg2`, `dECORE`) | `1.33e-15`, `1.87e-14`, `2.11e-15`, `0.0` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `d6a55d6e8548b148dfff7a7adcee35e6f9545cd490707fe648dd5c7ee782fa93` | Verified in fresh replay |
| Resource Ledger (SMU NUMA 2, 10t, `stack=48 GiB`) | Wall `7643s` (`2.12h`), Peak RSS `57.71 GiB` (replay `7.89 GiB`, `183s`) | `0 HQC`, `0` real QPU (Gate 6) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 3.00 Å`)

| Stage | Sweeps | Energy (Eh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---|
| `M=1000` | 6 | `-108.9612418048` | `6.56e-06` | 90 | 4.8 | Inherited 2-site `dw` |
| `M=2000` | 6 | `-108.9614566077` | `9.52e-07` | 305 | 16.6 | Inherited 2-site `dw` |
| `M=3000` | 6 | `-108.9614991402` | `3.57e-07` | 692 | 34.5 | Inherited 2-site `dw` |
| `M=4000` | 8 | `-108.9615066587` | `1.48e-07` | 1,713 | 60.3 | Inherited 2-site `dw` |
| `M=5000` | 6 | `-108.9615079683` | `1.40e-16`\* | 2,269 | 42.6 | 1-site + ME (zero-noise tail) |
| `M=6000` | 6 | `-108.9615095139` | `3.36e-16`\* | 3,118 | 57.7 | 1-site + ME (zero-noise tail) |
| `M=6000` polish | 5 | `-108.9615097473` | `3.02e-16`\* | 2,073 | 57.7 | Tail spread `1.16e-07 Eh` |
| Fresh Replay | — | **`-108.9615097473`** | — | 183 | 7.9 | `Δ = -1.42e-13 Eh`, **ALL GATES PASS** |

\* **Gate-5 Honesty (`convergence_bounds_gate5.json`):** 1-site zero-noise sweeps (`dw ~ 1e-16`) are excluded from discarded-weight extrapolation; using genuine 2-site `M=1000..4000` (`dw > 1e-12`):
- `M=5000 -> M=6000` step change: **`-1.55 µEh`**
- Linear 2-site `M=3000..4000` (`dw -> 0`): `-108.9615120055 Eh` (`-2.26 µEh` vs replayed `M=6000`)
- Linear 2-site `M=2000..4000` (`dw -> 0`, max residual `3.40 µEh`): `-108.9615187218 Eh` (`-8.97 µEh` vs replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (NOT claimed exact FCI).

## Campaign Status: ALL 9/9 N₂ GEOMETRIES COMPLETE (`0` Active SMU Jobs, `0` Real QPU)
- **9/9 geometries (`0.80–3.00 Å`)** completed high-`M` (`M=5000` short-bond `qat-direct`, `M=6000` equilibrium/stretched) SU(2) DMRG + zero-noise one-site polish + independent fresh-process Rayleigh replay (`|ΔE| <= 1.42e-13 Eh`, `|<S^2>| <= 6.71e-16`, `Tr(1-RDM) = 14.000000000000`).
- **ALL 9/9 geometries pass Gate 1 (`max|Δg2| <= 6.29e-13 Eh`, `dECORE = 0.0`):** all 3 legacy `#10` short-bond PySCF AO-rebuild failures (`0.80, 0.90, 1.00 Å`) are remediated via `--mode qat-direct` down to `8.88e-16..2.66e-15 Eh`.
- **Every single geometry beats QAT HCI by `-9.5 to -18.8 µEh` and QAT HI-VQE by `-64.7 to -281.0 µEh`**, with honest 2-site `dw > 1e-12` Gate-5 convergence bounds recorded in `results/n2_swarm/high_m/R*/convergence_bounds_gate5.json`.
