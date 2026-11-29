# [4Fe–4S] CAS(54e,36o): Milestone 3b SqDMRG Causal Attribution & Balanced-Fragment `12_34` `M=2000` Record

**Date:** 2026-11-29  
**Pinned QAT FCIDUMP (LF):** `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`  
**Rotated P2b Split-NO FCIDUMP:** `ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f`  
**Quantum Hardware / Emulator:** **`0` real QPU submissions** (`Helios-2E` emulator shots certified in `results/audits/4fe4s_m3a_helios2e_72q_CERT.md`).  
**Harvested Receipts:**
- `results/fe4s4_swarm/m3b_sqdmrg_complete/frag4_sqdmrg_campaign.json`
- `results/fe4s4_swarm/m3b_sqdmrg_complete/spincoupled_sqdmrg_summary.json`
- `results/fe4s4_swarm/flagship_12_34_m2000/{replay_M2000.json,spin_M2000.json,GATE_G2_SUMMARY.json,progress.json}`

---

## 1. Strict Gate-7 Provenance & Causal Attribution (`M = 1000` Complete 6-Arm Study)

All six SU(2) DMRG arms below ran in the **identical P2b split-localized natural-orbital Hamiltonian** (`ba283801...`) through `M = 250 → 500 → 1000`, followed by 4 sweeps of zero-noise 1-site polish, independent fresh-process Rayleigh replay (`|ΔE| ≤ 6.82×10⁻¹³ Eh`), and exact 2-RDM spin evaluation (`<S²> ≤ 1.26×10⁻¹³`).

| Arm | Ordering Architecture | Pairing | MPS Init (`occs`) | Replayed `M=1000` (Eh) | `Δ` vs Best (mEh) | `<S²>` | `Fe–Fe` Basin Found |
|---|---|---|---|---:|---:|---:|---|
| **`12_34` balanced-fragment (`control_classical_random`)** | Balanced 9-orb Fe+S Fiedler blocks | `12_34` | **`None` (unseeded)** | **`-327.2335679559`** | **`0.000`** | `1.26e-13` | **`Fe1–Fe2 \| Fe3–Fe4`** (`+3.69 / +3.69`) |
| `frag4_chi64_noisy` (Part 1) | Balanced 9-orb Fe+S Fiedler blocks | `12_34` | 1-body `occ_total` | `-327.2284175444` | `+5.150` | `6.99e-14` | Trapped AF (`Fe2–Fe4` only) |
| `control_bit_shuffled` (Part 1) | Balanced 9-orb Fe+S Fiedler blocks | `14_23` | 1-body `occ_total` | `-327.2245604551` | `+9.008` | `4.59e-14` | Trapped AF (`Fe2–Fe4` only) |
| `frag4_chi64_noisy` (Part 2) | Dimer-separated `[Fe_a,Fe_b \| S \| Fe_c,Fe_d]` | `12_34` | 1-body `occ_total` | `-327.2222114434` | `+11.357` | `1.19e-13` | Trapped AF (`Fe1–Fe3` only) |
| `frag4_chi128_ideal` (Part 1) | Balanced 9-orb Fe+S Fiedler blocks | `12_34` | 1-body `occ_total` | `-327.2205266024` | `+13.041` | `7.72e-14` | Trapped AF (`Fe2–Fe3` only) |
| `control_bit_shuffled` (Part 2) | Dimer-separated `[Fe_a,Fe_b \| S \| Fe_c,Fe_d]` | `14_23` | 1-body `occ_total` | `-327.2160223360` | `+17.546` | `1.06e-13` | Trapped AF (`Fe2–Fe4` only) |

### Key Scientific Conclusions (Gate-7 Honest Framing)
1. **Negative SqDMRG Ablation (1-Body Occupation Seeding Hurts):** Across all four `occs`-seeded runs (`frag4_chi128_ideal`, `frag4_chi64_noisy` Part 1 & Part 2, and `control_bit_shuffled`), passing spin-summed 1-body orbital occupations (`occ_total`) into `get_random_mps(occs=...)` over-constrained the initial `M = 250` SU(2) basis and trapped DMRG in excited AF-dimer spin basins (`+5.15` to `+17.55 mEh` higher, wrong `ferro` pairs).
2. **Positive Topology Discovery (Balanced-Fragment `12_34` Ordering Wins):** Unseeded SU(2) DMRG (`occs = None`) in the balanced 9-orbital Fe+S Fiedler block ordering (`fiedler_block(F_1+F_2) + fiedler_block(F_3+F_4)`) drops directly into the true double-exchange **`Fe1–Fe2 | Fe3–Fe4`** ground-state basin (`n_open = 20`, `Fe1–Fe2 = +3.688`, `Fe3–Fe4 = +3.689`, all four inter-dimer `-4.53` to `-4.62`), reaching **`-327.23356796 Eh`** at `M = 1000` — **`-1.89 mEh` below polished P2b `M = 1000`** (`-327.23167459 Eh`) and **`-3.09 mEh` below Lane A `M = 1000`** (`-327.23048145 Eh`).
3. **Exact Role of `Helios-2E` (No Overclaim):** The only `Helios-2E` input entering the winning `12_34` balanced-fragment lane is the discrete **3-way dimer pairing (`12_34`)** extracted from the 2-body `<Sz_a Sz_b>` spin-pair correlators (`+8.53` noisy / `+8.19` ideal vs `-8.60 / -8.92`), which matches classical BS-UHF / P2b pairing. We therefore frame the extended `M = 2000 → M = 3000` run honestly as **SU(2) DMRG in a balanced-fragment `12_34` Fiedler ordering (pairing confirmed by both 72q `Helios-2E` `<Sz_a Sz_b>` and classical BS-UHF; unseeded `occs = None` MPS init)** — not as a quantum-derived speedup over classical pairing.

---

## 2. Balanced-Fragment `12_34` `M = 2000` Replayed & 2-RDM Spin-Checked Record

Extending the replayed `M = 1000` state (`-327.23356796 Eh`) in `/home/hclau/swarm_runs/fe4s4/helios_frag4_12_34_m2000_m3000/` yielded a complete, polished, fresh-replayed, and exact 2-RDM spin-verified `M = 2000` variational singlet:

| Quantity | Value | Reference / Gate |
|---|---:|---|
| **Fresh-Process Replayed Energy (`M = 2000`)** | **`-327.2382606764 Eh`** | `replay_M2000.json` (`wall = 609.6 s`) |
| Pre-polish 2-site Rayleigh → Post-polish 1-site | `-327.23817936` → `-327.23826068 Eh` | Smooth `-0.0813 mEh` polish lowering |
| Replay Agreement `ΔE` / Norm | `4.55×10⁻¹³ Eh` / `1.000000000000000` | PASS (`< 1e-8 Eh`) |
| Exact 2-RDM Energy Delta / `Tr(1-RDM)` | `-2.61×10⁻¹² Eh` / `54.0000000000002` | PASS |
| **Exact Singlet `<S²>`** | **`1.51×10⁻¹³`** | PASS (`< 1e-5`) |
| **Spin Basin (`Fe–Fe <S_A·S_B>`)** | **`Fe1–Fe2 = +3.6249`, `Fe3–Fe4 = +3.6264`** | Inter-dimer `-4.45` to `-4.57`, `n_open = 20` |
| **Margin vs Lane A `M = 2000`** (`-327.2369974 Eh`) | **`-1.263 mEh`** | New project `M = 2000` record |
| **Margin vs P2b `M = 2000`** (`-327.2369135 Eh`) | **`-1.347 mEh`** | Same P2b split-NO basis! |
| **Margin vs IBM/RIKEN BS-SQD** (`-327.235076 Eh`) | **`-3.185 mEh`** | At `M = 2000` alone (`<S²> = 1.5e-13`) |
| **Margin vs QAT TrimCI** (`-327.175 Eh`) | **`-63.261 mEh`** | — |

### Live `M = 3000` Continuation on SMU (`PID 1573396`)
- Sweep 0 (`M = 3000`, noise `1e-5`) completed at **`-327.23942755 Eh`** with **`DW = 1.79×10⁻⁵`** (`3.1×` smaller than Lane A `M = 3000`'s `5.50×10⁻⁵`), and Sweep 1 reached **`-327.23956879 Eh`** at `Site 20–21` before hitting a server RAM spike at `Site 18–19`.
- Cleanly resumed on `2026-11-29 13:06 SGT` (`PID 1573396`, `/home/hclau/swarm_runs/fe4s4/helios_frag4_12_34_m3000_v2/`, 4 zero-noise sweeps `0.0,0.0,0.0,0.0`, `--no-cached-contraction --stack-gib 28 --threads 20 --interleave=all`, followed by automatic 1-site polish + fresh replay + exact 2-RDM `<S²>`) targeting **`< -327.240 Eh`**.
