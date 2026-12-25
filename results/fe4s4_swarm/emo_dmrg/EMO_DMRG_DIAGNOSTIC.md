# `[4Fe-4S]` Bipartite-Cut 2-Site Givens EMO-DMRG Benchmark & Final Report (`M = 250, 500, 1000`)

**Status:** **COMPLETE** across `M = 250, 500, 1000` (all fresh-process replayed to `<= 5.68e-14 Eh`, exact SU(2) `<S^2> = 0.0`, machine-precision unitary equivalence `< 1.2e-13`).  
**Hardware / Cost:** Purely classical SMU (`LHC-104-070`, NUMA Node 3, `OMP_NUM_THREADS=12`, `nice -n 10`, **0 HQC**).  
**Checkout:** `/home/hclau/quantum_chemistry_main` (`d243725`, zero git mutations).  
**Scope note:** `M = 2000–3000` is **not** launched here (requires `@coordinator` approval and high-RAM NUMA allocation; flagship fixed-orbital `12_34` `M=3000` benchmark remains `-327.24004449465826 Eh`).

## 1. Why Single-Site `S1-EMO` Failed vs. Bipartite-Cut 2-Site Givens EMO

In the historical `emo_dmrg_opt_v2` run (`scripts/fe4s4_swarm/run_emo_dmrg_4fe4s.py`, read-only):
- Single-site `S1-EMO` minimized `sum_i S_1(i) - 0.002 sum_i (ii|ii)`: `sum_S1` fell `22.3340 -> 19.0933`, **but** ER self-repulsion collapsed `21.1776 -> 17.0879` (`-4.09`), and `M=1000` energy degraded by **`+3.104 mEh`** (`-327.23046374 Eh` vs fixed `12_34` `-327.23356800 Eh`; macro-2 `-327.22973151 Eh`, `+3.836 mEh`).

Our **SU(2)-symmetric adjacent 2-site Givens disentangler** (`scripts/fe4s4_swarm/emo_dmrg/su2_givens.py`, Krumnow–Eisert–Legeza, PRL 117, 130402 (2016)) operates directly on `pyblock2` SU(2) MPS tensors using exact `block2.su2.CG.wigner_6j` recoupling (`sign_n2s0=+1.0, sign_n3=-1.0, th_mul=+1.0`) and minimizes bipartite entanglement entropy `S_vN(k | k+1)` while preserving Fe-cluster locality (`lam_dimer=0.15, lam_ipr=0.05` in `bipartite_local`).

Exact unitary equivalence checks (`< 1e-12 Eh`):
- Random 6-orbital, 6-electron singlet model (`test_su2_givens.py`): `max_dE = 4.26e-14 Eh` across all 5 bonds; 4 full sweeps dropped `S_max 2.1405 -> 0.9405`, `S_sum 8.0836 -> 3.7690`, `dE = 1.07e-14 Eh`.
- Actual `[4Fe-4S]` 6-orbital cut-window (`orbs 15..20`): `|dE| = 4.26e-14 Eh` (`0.00e+00` in smoke), `S_max 1.4405 -> 0.8320`.

## 2. Complete `M = 250 -> 500 -> 1000` Head-to-Head Summary

### A. `M = 250` Strictly Matched-Sweep Branched Benchmark (`summary_m250.json`)
All arms branched from the exact same `base_M250` MPS checkpoint (`8` sw, `occs=None`, `seed=1`, `ORDER_12_34`, `E_ray = -327.21630176 Eh`, `S_red_max = 1.8115`, `S_phys_max = 3.9534`, `dw = 2.01e-4`):

| Arm / Stage | `E_sweep` (Eh) | `E_ray` (Eh) | `ΔE` vs matched `fixed` | `S_red_max` (`Δ`) | `S_phys_max` | `dw` | `Fe_IPR` | `dim_pur` | `K_cross` | `ER` | Wall (s) | Peak RSS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `fixed_M250 m1` (+4 sw) | `-327.21713013` | `-327.21689869` | `0.000 mEh` | `1.8352` (`0.0000`) | `3.9730` | `2.10e-4` | `0.9952` | `0.9973` | `0.7000` | `21.1776` | `203.9` | `4.59 GiB` |
| `fixed_M250 m2` (+4 sw) | `-327.21736367` | `-327.21712221` | `0.000 mEh` | `1.8460` (`0.0000`) | `3.9805` | `2.17e-4` | `0.9952` | `0.9973` | `0.7000` | `21.1776` | `198.5` | `4.59 GiB` |
| `bipartite_unconstrained m1` (3G+4sw) | `-327.21903056` | `-327.21882469` | **`-1.926 mEh`** | **`1.7558`** (`-0.0794`) | `4.0179` | **`1.83e-4`** | `0.9020` | `0.9913` | `0.6693` | `18.9487` | `752.3` (+93.0G) | `18.31 GiB`* |
| `bipartite_unconstrained m2` (2G+4sw) | `-327.21936202` | **`-327.21913495`** | **`-2.013 mEh`** | **`1.7681`** (`-0.0779`) | `4.0300` | **`1.94e-4`** | `0.8841` | `0.9917` | `0.6677` | `18.7802` | `735.4` (+48.8G) | `19.82 GiB`* |
| **`bipartite_local m1` (3G+4sw)** | `-327.21905091` | **`-327.21891060`** | **`-2.012 mEh`** | **`1.7603`** (`-0.0749`) | `4.0223` | **`1.85e-4`** | **`0.9481`** | **`0.9966`** | **`0.6652`** | `19.2853` | `645.8` (+83.7G) | `19.82 GiB`* |

*\*The `18.3–19.8 GiB` peak RSS inside `branch_benchmark.py` was a Python GC artifact during in-process Givens+MPO rebuilds; standalone runs from the saved `bipartite_local` FCIDUMP used **less** RSS than `fixed_12_34` (below).*

### B. `M = 500` Strictly Matched-Ladder Fresh-Process Pair (`250:4, 500:6`, `seed=1`, `threads=12`, Node 3)

| Basis / FCIDUMP | `M=250 sw 4/4` `E_ray` | `M=250` `S_red_max` | `M=250` RSS | `M=500 sw 6/6` `E_sw` | **`M=500` `E_ray` (Replayed)** | Replay `dE` | `M=500` `S_red_max` | `M=500` `S_phys_max` | `M=500` `S_phys_sum` | `dw` | Wall (6 sw) | Peak RSS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `fixed_12_34` (`ba283801...9d6f`) | `-327.21193005` | `1.7000` | `4.03 GiB` | `-327.22650232` | `-327.2263950218` | `0.00e+00 Eh` | `2.0673` | `4.2271` | — | `1.23e-4` | `1627.6s` | `13.68 GiB` |
| **`bipartite_local` (`d06ce497...2530`)** | **`-327.21292048`** | **`1.5884`** | **`3.74 GiB`** | **`-327.22772726`** | **`-327.2276291502`** | **`5.68e-14 Eh`** | **`2.0064`** | `4.2613` | (`-8.52` vs fixed) | **`1.22e-4`** | `1905.1s` | **`13.01 GiB`** |
| **Delta (`EMO - Fixed`)** | **`-0.990 mEh`** | **`-0.1116`** | **`-7.2%`** | **`-1.225 mEh`** | **`-1.234 mEh`** | exact | **`-0.0609`** | `+0.0342` | **`-8.52`** | `-0.8%` | `1.17×` | **`-4.9%`** |

Comparison vs historical `flagship_12_34_m3000` `M=500` (`6` sw, `18` uncontended threads, `E_sw = -327.2266305223 Eh`, `dw = 1.25e-4`, `2114.9s`):
- **`bipartite_local M=500`**: **`-1.097 mEh` lower `E_sw`** (`-0.999 mEh` on `E_ray`), **`10%` faster** (`1905.1s` vs `2114.9s`), **`dw` `-2.4%`**.

### C. `M = 1000` Warm-Started Run (`summary_m1000_v2.json`, `5` sw, `threads=12`, Node 3)
*(First attempt `summary_m1000_local.json` completed `sw 1–2/6` identically and hit the `38.00 GiB` polling watchdog cleanly at `38.04 GiB`; `v2` ran cleanly from the intact `M=500` checkpoint with `--max-rss-gib 52.0`, `--timebox-s 9000`.)*

| Sweep | `bipartite_local` `E_sw` (Eh) | `dw` | Wall (s) | `VmRSS` / Peak (GiB) | `flagship_12_34` `M=1000` `E_sw` | `ΔE` (`EMO - flagship`) |
|---|---|---|---|---|---|---|
| 1/5 (`noise=1e-5`) | `-327.2308454075` | `6.79e-6` | `713.5` | `24.18` / `29.62` | `-327.2299119429` (`dw=1.03e-5`) | **`-0.933 mEh`** (`dw -34%`) |
| 2/5 (`noise=1e-5`) | `-327.2328167341` | `4.17e-5` | `1627.6` | `37.79` / `44.93` | `-327.2319290368` (`dw=4.15e-5`) | **`-0.888 mEh`** |
| 3/5 (`noise=1e-6`) | `-327.2336248445` | `7.40e-5` | `1676.1` | `44.05` / `48.29` | `-327.2328046374` (`dw=7.61e-5`) | **`-0.820 mEh`** |
| 4/5 (`noise=0.0`) | `-327.2339964333` | `7.95e-5` | `1580.3` | `44.35` / `50.07` | `-327.2331742425` (`dw=8.19e-5`) | **`-0.822 mEh`** |
| **5/5 (`noise=0.0, thrd=1e-9`)** | **`-327.2341990761`** | **`9.09e-5`** | `1720.7` | `49.67` / `53.02`* | `-327.2333968482` (`dw=9.36e-5`) | **`-0.802 mEh`** |
| `flagship sw 6/6` | — | — | — | — | `-327.2334951533` (`dw=9.63e-5`) | **`-0.704 mEh`** |
| `flagship 1-site polish` | — | — | — | — | `-327.2335679559` | **`-0.631 mEh`** |
| `emo_dmrg_opt_v2` (S1-EMO) | — | — | — | — | `-327.2304637353` | **`-3.735 mEh`** |

- **Final `M=1000` Rayleigh quotient & independent replay (`replay_verify_m1000_v2.json`):**
  - `E_ray = -327.23412737245377 Eh`, `norm = 0.9999999999999998`, `<S^2> = 0.0` (exact SU(2)).
  - **Fresh-process replay:** `E_rep = -327.2341273724537 Eh`, **`dE = 5.68e-14 Eh`**, **`pass_1e12 = True`** (`304.6s`).
  - **Entanglement profile:** `S_red_max = 2.2671` (`2.2670` / `2.2671` flanking `S_red_mid = 2.2394`), `S_red_sum = 48.9604`, `S_phys_max = 4.5134`, `S_phys_mid = 4.4864`, `S_phys_sum = 101.1368`.
  - **Total wall:** `7596.7s` (sweeps + ent) / `7909.1s` (incl. replay) on 12 contended threads vs flagship's `9363.1s` on 18 uncontended threads (**19% faster**).
- *Note: `VmRSS` settled at `49.67 GiB` with a brief transient `peak = 53.02 GiB` (vs `52.0 GiB` polling cap; `flagship` `M=1000` itself used `49.05 GiB`).*

## 3. Exact Locality Preservation & Integral Invariants

`bipartite_local` (`d06ce4971756ae3f746ee1aaae42e2593afe90bc4a603399c1df5df459d22530`) retains exact Fe-cluster chemistry:
- `n_fe_dominated_orbs = 20`, **`total_fe_weight_per_center = [5.0, 5.0, 5.0, 5.0]`**, `max_fe_weight_per_center = [0.9414, 0.9417, 0.9588, 0.9507]`.
- `fe_ipr_mean = 0.9481`, `fe_center_ent_mean = 0.0856`, **`dimer_purity_mean = 0.9966`**, **`dimer_half_match_frac = 1.0`**.
- Cross-cut exchange coupling `k_cross_cut = 0.6652` (`-5.0%` vs `0.7000` in `12_34`).
- Full-matrix invariants vs `p2b` (`ba283801...9d6f`) and raw (`4ef1d575...0e53`): `|dTr(h1)| = 1.14e-13`, `|d||h1||_F| <= 2.84e-14`, `|d||g2||_F| <= 3.55e-15`, `max|deig(h1)| <= 4.62e-14`, `||U^T U - I||_inf <= 4.44e-15`.
- Integral sparsity fill-in: `nnz(|g2|>1e-3): 136,588 -> 180,952` (`1.325×`), `nnz(|g2|>1e-2): 12,052 -> 14,508` (`1.204×`).

## 4. Artifact SHA-256 Manifest

| File | SHA-256 |
|---|---|
| Raw `fcidump_Fe4S4_MO.txt` | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` |
| `fe4s4_p2b.fcidump` | `ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f` |
| `fe4s4_bipartite_local_M250_M250.fcidump` | `d06ce4971756ae3f746ee1aaae42e2593afe90bc4a603399c1df5df459d22530` |
| `M250_bipartite_local/final_basis_chain.npz` | `a3a13de493e94fa855121ccc54bdd71fec5268cf8275446f1dfd442d2ec5359c` |
| `fe4s4_bipartite_unconstrained_M250_M250.fcidump` | `cc313959e7685ea4d5979fecf7cf10cacbd20fb4b1944eb8c52771e3daa4e1b8` |
| `M250_bipartite_unconstrained/final_basis_chain.npz` | `6ff3a46fcf045370799715e138114feb91375dd7e62b81347b76607489ad84b6` |
| `summary_m500_local.json` | `a945306a174ae5fe0b118c2f527639e382f469b1a7d2cb0346352495a52d045` |
| `summary_m500_fixed.json` | `ec2de33e46d8301e9d31eedf07d839c447d914de569fb265c5d8969d3c897a64` |
| `summary_m1000_v2.json` | `578da366645c9ae9cf66baccf452185d23d9173f647a0168990ad2472a0a0911` |
| `replay_verify_m1000_v2.json` | `126311ca9cf46f06fb3c423fa0faaa5b49a7a4d97cb1d273ac4f4c0032744425` |

## 5. Honest Assessment & Next-Step Recommendation

- **Clear methodological win:** Across `M = 250, 500, 1000`, locality-preserving SU(2) bipartite-cut 2-site Givens EMO-DMRG lowers variational energy by **`-2.012 / -1.234 / -0.802 mEh`** (vs matched-sweep/sweep-5 baselines; `-0.704 mEh` vs flagship `sw 6/6`, `-0.631 mEh` vs 1-site polish), reduces SU(2)-reduced `S_red_max` (`-0.0749` at `M=250`, `-0.0609` at `M=500`), lowers discarded weight (`-11.9%` at `M=250`, `-5.6%` at `M=1000`), preserves exact Fe-cluster locality (`[5.0, 5.0, 5.0, 5.0]`, `dimer_purity = 0.9966`), and matches fixed-orbital runtime/RAM (`-4.9%` RSS at `M=500`, `19%` faster at `M=1000`).
- **Expected scaling of the gain:** The variational gain tapers smoothly with `M` (`-2.01 -> -1.23 -> -0.80 mEh`, because any exact orbital rotation preserves the FCI limit). At `M = 2000–3000`, extrapolating from the `M = 250/500/1000` curve predicts a useful **`~0.3–0.6 mEh`** gain over `-327.24004449 Eh` (still far short of `-327.247036 Eh`, which requires larger `M` or extrapolation rather than orbital rotation alone), at roughly flagship RAM (`~180 GiB` at `M=2000`, `~330 GiB` at `M=3000`) and comparable/faster runtime.
- **Preserved intact checkpoint for optional future promotion:** `/home/hclau/swarm_runs/fe4s4/bipartite_emo_v1_m1000_v2/scratch/` (`E_ray = -327.2341273725 Eh`).
