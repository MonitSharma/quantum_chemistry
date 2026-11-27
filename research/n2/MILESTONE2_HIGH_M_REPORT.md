# N₂ cc-pVDZ CAS(14e,28o): Milestone 2 — High-M SU(2) DMRG Classical Record Campaign

**Date:** 2026-11-27  
**Owner:** `n2` (Swarm Campaign)  
**Campaign Script:** `scripts/n2_swarm/n2_high_m_campaign.py` & `scripts/n2_swarm/launch_high_m_geom.sh`  
**Compact Receipts:** `results/n2_swarm/high_m/R2-00/{progress.json,replay.json,convergence_bounds_gate5.json}`  
**Retained MPS Checkpoints (SMU):** `/home/hclau/swarm_runs/n2/m2_high_m/R2-00/scratch/` (source Oct-6 checkpoints untouched)

## 1. Batch 1 Complete: `R = 2.00 Å` (`M = 6000` SU(2) DMRG, One-Site Polished & Fresh-Process Replayed)

`R = 2.00 Å` was previously the tightest point on the N₂ dissociation curve (`-0.6 µEh` below QAT HCI at Oct-6 `M = 4000`, with a `-21.0 µEh` `M=3000 -> 4000` step). Continuing from a read-only copy of the retained `M = 4000` SU(2) MPS (`ket.dot == 1`, low-RSS 1-site + subspace expansion) through `M = 5000 -> 6000` + 5-sweep zero-noise one-site polish + independent fresh-process replay yields a **25× wider variational margin below QAT HCI**:

| Quantity | Value | Gate / Reference |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M=6000`)** | **`-108.9852039094 Eh`** | Exact Rayleigh `<H>/<1>` |
| Source Polish Optimizer Energy (`M=6000`) | `-108.9852039094 Eh` | `delta_eh = -1.28e-13 Eh` (**PASS `< 1e-8`**) |
| **Margin vs QAT HCI (`-108.9851887 Eh`)** | **`-15.2 µEh`** | Was `-0.6 µEh` at `M=4000` (**25× wider**) |
| **Margin vs QAT HI-VQE (`-108.9849804 Eh`)** | **`-223.5 µEh`** | Deep variational benchmark |
| Margin vs Oct-6 Replayed `M=4000` (`-108.9851893105 Eh`) | `-14.6 µEh` | Monotonic variational gain |
| Exact Singlet `<S^2>` (fresh MPO) | `6.71e-16` | **PASS `< 1e-5`** (Gate 4) |
| Norm `<Psi\|Psi>` / Electron Trace `Tr(1-RDM)` | `0.9999999999999983` / `14.000000000000004` | **PASS** (Gate 4) |
| Gate 1 Tensor Equivalence (fresh check vs pinned QAT FCIDUMP) | `max\|Δh1\|=6.75e-14`, `max\|Δg2\|=1.55e-14`, `\|ΔECORE\|=0.0`, `orth=8.88e-16` | **PASS `< 1e-12`** (Gate 1) |
| Pinned QAT FCIDUMP SHA-256 | `946fa3c8aff867deb008cd3498c940fb23f582f9478c7101ba523a327114a00a` | Verified in fresh replay |
| Rotated D2h-NO FCIDUMP SHA-256 | `f0cb4932dfeb3fbab21004bb064f77a7d43b517eef056d54de631fc6ad9f1bf5` | Verified in fresh replay |
| Retained MPS Bond Dimension / Location | `M = 6000`, `/home/hclau/swarm_runs/n2/m2_high_m/R2-00/scratch/` | Persisted on disk (Gate 2) |

### M-Ladder & Gate-5 Convergence Bounds (`R = 2.00 Å`)

| Stage | Sweeps | Energy (Eh) | Step ΔE (µEh) | Final Sweep `dw` | Wall (s) | Peak RSS (GiB) | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `M=1000` (inherited 2-site) | 6 | `-108.9846338643` | — | `1.01e-05` | 90 | 4.3 | Genuine 2-site `dw` |
| `M=2000` (inherited 2-site) | 6 | `-108.9851036234` | `-469.8` | `2.02e-06` | 290 | 14.3 | Genuine 2-site `dw` |
| `M=3000` (inherited 2-site) | 6 | `-108.9851724781` | `-68.9` | `7.44e-07` | 737 | 28.6 | Genuine 2-site `dw` |
| `M=4000` (inherited 2-site) | 8 | `-108.9851934358` | `-21.0` | `3.39e-07` | 1,727 | 54.2 | Genuine 2-site `dw`; Oct-6 polished replay `-108.9851893105` |
| `M=5000` (1-site + ME) | 6 | `-108.9851985572` | `-9.25` (vs replayed M4000) | `1.75e-16`\* | 4,006 | 37.3 | Zero-noise final 2 sweeps |
| `M=6000` (1-site + ME) | 8 | `-108.9852033627` | `-4.81` | `1.14e-16`\* | 8,001 | 47.9 | Zero-noise final 2 sweeps |
| `M=6000` (1-site polish) | 5 | `-108.9852039094` | `-0.55` | `1.74e-16`\* | 2,714 | 47.9 | Tail spread `3.01e-07 Eh` |
| Fresh Replay (`--mode replay`) | — | **`-108.9852039094`** | `Δ = -1.28e-13 Eh` | — | 271 | 6.5 | **ALL GATES PASS** |

\* **Gate-5 Transparency Note:** In 1-site zero-noise sweeps (`M=5000, 6000`), `pyblock2` reports machine-zero `dw ~ 1e-16`, which is **not** a 2-site truncation error. Our Gate-5 extrapolation (`convergence_bounds_gate5.json`) strictly filters to genuine 2-site discarded weights (`dw > 1e-12`, `M=1000..4000`):
- Linear `M=3000..4000` (`dw -> 0`): `-108.9852109 Eh` (`-7.0 µEh` below replayed `M=6000`)
- Linear `M=2000..4000` (`dw -> 0`, max fit residual `0.43 µEh`): `-108.9852119 Eh` (`-8.0 µEh` below replayed `M=6000`)
- **Label:** `VALIDATED` finite-`M` variational record (`-15.2 µEh` below QAT HCI, within `~7–8 µEh` of diagnostic FCI limit; NOT claimed exact FCI).

## 2. Resource Ledger (Gate 6)
- **Host / Placement:** `LHC-104-070`, SMU NUMA 2 (`nice -n 10 numactl --cpunodebind=2 --membind=2`), 10 OpenMP threads, `stack_mem = 48 GiB`, `max_rss_gib = 95 GiB`.
- **Wall Time:** `4,006s` (`M=5000`) + `8,001s` (`M=6000`) + `2,714s` (polish) + `271s` (fresh replay) = **`14,992s` (`4h 10m`)**; **Peak RSS = `47.85 GiB`** (replay `6.50 GiB`).
- **Quantum Hardware / Emulator:** **`0` HQC, `0` real QPU submissions** (purely classical SU(2) DMRG).

## 3. Ongoing Batch 2 Queue
- **`R = 1.20 Å` (`M=5000:6, 6000:6`):** Launched on SMU NUMA 2 (`/home/hclau/swarm_runs/n2/m2_high_m/R1-20/`, wrapper PID `3429238`, Python PID `3429242`, 10 threads, `stack=48 GiB`, Gate 1 verified `dh1=1.00e-13, dg2=6.29e-13`). Currently the tightest remaining geometry (`-5.7 µEh` vs QAT HCI at Oct-6 `M=4000`).
- **Next queued:** `2.50 Å` (`-8.3 µEh`), `3.00 Å` (`-8.9 µEh`), `1.50 Å` (`M=6000`), and `0.80–1.00 Å` (`--mode qat-direct` rotating pinned QAT FCIDUMPs directly by `U_qat_to_d2h_no` to clear the legacy PySCF `3–6e-12` ERI floor).
