# Quantum Computing Research Roadmap — Tracks A, B, and C

**Created:** 30 November 2026  
**Target Hardware:** Quantinuum `Helios-1` (98 all-to-all $^{137}\text{Ba}^+$ physical qubits; visible in Nexus alongside `Helios-1SC`, `Helios-1E`, `Helios-2E`, `Helios-2SC`)  
**Policy:** Every circuit is pre-verified on `Helios-1SC` (`0 HQC`) and `Helios-2E` emulator before any explicitly user-authorized `Helios-1` hardware submission with hard `max_cost` caps.

---

## Certified 25 December 2026 Closure (`0` New Real `Helios-1` HQC; Permanent Cap `30 jobs = 5,073.44 HQC`)

- **Permanent real `Helios-1` cap ([`zero_new_helios1_audit.json`](../results/audits/zero_new_helios1_audit.json), `PASS`):** `30` jobs = **`5,073.44 HQC`** (`29` Dec 1–2 jobs = `4,736.24 HQC` + Dec 24 job `baec4515` = `337.20 HQC`). `0` new real `Helios-1` HQC spent.
- **Track A (`4fe4s_spsci_12m_helios1_CERT.json`, `PASS`):** Dec 24 `72q SPSCI 12.0M` (`E=-327.23548354`, `E_P=-327.23869465 Eh`, `10/10` shuffles `p=1/11=0.0909`) + full 6-state **`20.0M` stretch** (`E=-327.236211 / E_P=-327.239355 Eh`, `-1.135 mEh` vs IBM/RIKEN, `-2.495 mEh` vs PrOSCI `3M`, `+40.0 µEh` vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles; classical `all-strings E_P=-327.240420 Eh`; no QA claim) + `[[74,72,2]]` X-check diagnosis (`4fe4s_iceberg_74_72_2_diag_CERT.json`, `PASS_WITH_MINOR_NOTES`).
- **Track B (`4fe4s_dynamics_32q36q_CERT.json`, `PASS`):** `20q–36q` spin+ligand dynamics with independent `U(1)`-MPS TEBD (`958.5× MAE` / `854.4× max` divergence at `36q/20q`) + full `4/4` **`TDVP v3 M=512`** (`32q S_max=5.298`, **`36q S_max=5.533`**, `|TDVP-TEBD|=0.19982`, opposite `Fe4` sign), bridging-S ablation `0.8773`/`1.0164`, `39/39` official `Helios-1SC` quotes (`31,976.0 HQC`), `SelenePlus` (`0.0 HQC`) calibration; v1 archived.
- **Track C (`n2_early_ftqc_helios1e_CERT.json`, `PASS`):** `37/37` `Helios-1SC` quotes (`7,702.0 HQC` replay blueprint), exact `[[8,6,2]]` / mid-circuit flag (`0.0 → 1.0`) / `56q` (`2Im = -0.782325`, `33.93σ`) proofs, `2` `SelenePlus` (`0.0 HQC`) receipts.
- **`N₂` High-`D` Deployable (`n2_high_d_hybrid_CERT.json`, `PASS`):** `D = 9.5M` (`max_open = 12`) crosses **strictly below QAT HI-VQE on ALL 4/4 primary anchors** (`-30.65` to `-115.27 µEh`; honest null `|X_Q| ≤ 0.008 µEh`).
- **`[4Fe–4S]` Classical EMO (`4fe4s_emo_dmrg_CERT.json`, `PASS`):** Bipartite-cut 2-site Givens SU(2) EMO-DMRG (`M=250: -2.012`, `M=500: -1.234 / RSS -4.94%`, `M=1000 v2: E_sw=-327.23419908 / E_ray=-327.23412737 Eh`, `-0.802 mEh` vs flagship `sw5`, `-3.735 mEh` vs `S1-EMO`).

## Zero-HQC follow-up analyses and beyond-workstation scaling (5–6 December 2026)

Three zero-HQC campaigns (`0` additional QPU credits) closed the immediate Dec 2 analysis items and mapped the beyond-workstation dynamics window on SMU (`LHC-104-070`):

### 1. N₂ equal-HQC error-detection verdict (`0` new HQC, Dec 2 real `Helios-1` archive)
Using exact linear Nexus billing (`5.00 + c_b · N` HQC/basis, verified against 20-shot and 2,400-shot receipts), at the physical circuit's exact spend **`B = 638.04 HQC`** (`2,400` physical shots/basis vs. `940` encoded `[[4,2,2]] × 2` shots/basis), empirical subsampling (`6,000` trials) yields ([script](../scripts/hardware/analyze_n2_equal_hqc.py) · [JSON](../results/helios1_pathways_n2_followup/n2_equal_hqc_analysis.json)):

| Stretched N₂ `2.00 Å` (`m = 3`, real `Helios-1`) | Full-archive bias (`mEh`) | RMSE at equal `638.04 HQC` | Equal-HQC win rate | Crossover `B*` |
|---|---:|---:|---:|---:|
| Physical `4q` (raw, `2,400`/basis) | `+21.40 ± 3.80` | `21.82 mEh` | — | — |
| Encoded `[[4,2,2]] × 2` (stabilizers only, `940`/basis) | `+11.66 ± 3.60` | **`12.42 mEh`** | **`95.2%`** vs. raw phys | **`50.9 HQC`** |
| Physical `4q` + free Z `N = 2` PS (`98.2%` surv) | `+9.95 ± 3.17` | **`10.46 mEh`** | Beats stab-only enc | `None` (stab-only loses) |
| **Encoded `[[4,2,2]] × 2` + stabilizers + free logical `N_L = 2` PS** (`95.0%` surv) | **`+6.56 ± 3.21`** | **`7.69 mEh`** | **`75.4%`** vs. `N=2`-PS phys | **`196.4 HQC`** |

Applying the same free Z-basis particle-number check inside the logical code space (`N_L = 2` on verified `+1`-sign logical Z operators `Z₀Z₂, Z₀Z₁, Z₄Z₆, Z₄Z₅`) catches 15 logical-leakage shots (`95.6% → 95.0%`) while preserving `[[4,2,2]]`'s X/Y stabilizer error detection (`XXXX/YYYY = +1`), giving a genuine equal-HQC win over even `N = 2`-post-selected physical `4q` past `B* ≈ 196 HQC`.

### 2. N₂ high-`D` deployable `D₂h-A_g` spin-complete hybrid singlet (`0` new HQC, SMU NUMA 1)
Scaling the archived 56-qubit `Helios-2E` VGSQD seed (`26` half-strings) and matched classical HF control to **`D = 2,500,000`** exact spin-complete `D₂h-A_g` determinants via grid-free sparse CSR (`chemistry/spinsafe/sparse.py`, `18.38 GiB` peak RSS, `⟨S²⟩ ≤ 1.44×10⁻¹⁶`, `res ≤ 1.86×10⁻⁸ Eh`) across all 4 anchor geometries cut the Milestone 4 hybrid gap to QAT HI-VQE by **`33×–49×`** ([script](../scripts/n2_swarm/run_n2_high_d_hybrid.py) · [summary](../results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_summary.json)):

| Anchor `R` | `vgsqd_pooled_qre` `D = 2.5M` (`Eh`) | vs. QAT HI-VQE (`µEh`) | M4 Gap (`µEh`) | `classical_control` `D = 2.5M` (`Eh`) | `X_Q` at `250k` (`mEh`) | `X_Q` at `2.5M` (`µEh`) |
|---:|---:|---:|---:|---:|---:|---:|
| `1.10 Å` | `-109.28086392` | **`+181.2`** | `+8,822` | `-109.28086419` | `+1.32` | `-0.26` |
| `1.50 Å` | `-109.12809442` | **`+325.8`** | `+13,160` | `-109.12809099` | `+9.54` | `+3.42` |
| `2.00 Å` | `-108.98430067` | **`+679.7`** | `+22,263` | `-108.98428836` | `+38.14` | `+12.30` |
| `3.00 Å` | `-108.96065702` | **`+571.7`** | `+21,911` | `-108.96064458` | `+81.00` | `+12.44` |

Multi-reference VGSQD seeding gives a large head start at intermediate `D = 250k` (`+1.3` to `+81.0 mEh`), then converges to near-parity with matched classical EN-PT2 by `D = 2.5M` (`X_Q = -0.26 to +12.44 µEh`), confirming honest `X_Q` convergence while bringing all 4 anchors within `0.18–0.68 mEh` of HI-VQE (`D = 6M–8M` on SMU is projected to cross below HI-VQE).

### 3. `[4Fe–4S]` `20q → 36q` ab-initio Fe-3d + bridging-sulfur GSE-TDVP entanglement wall (`0` HQC, SMU NUMA 2)
Adding the strongest ab-initio bridging sulfur orbitals from `p2b_circuit_params.npz` to the 20-spin Track B model and evolving with verified **2nd-order complex-factored GSE-TDVP** (`cutoff=0.0`, verified to **`≤ 1.3×10⁻⁴`** against exact `20q` Krylov across `t ∈ [0.8, 1.6, 2.5, 4.0]`, fixing an initial 2-step `Sz_L` sector-wall artifact) maps out the exact beyond-workstation classical wall ([script](../scripts/track_b/benchmark_fe4s4_spin_ligand_dynamics.py) · [design](../results/track_b_spin_dynamics/spin_ligand_scaling_design.json) · [TDVP v2 results](../results/track_b_spin_dynamics/spin_ligand_tdvp_results_v2.json)):

| Model | `S_z = 0` Dim | Edges | TDVP `M=128→256` Drift (`t=2.5 / t=4.0`) | Peak `S_max` (`M=256`) | `M=256` Wall (12c) | Native `Helios-1` `RZZ` (`t=2.5 / t=4.0`, `0 CX/SWAP`) | Proj. `Helios-1` `S_z=0` Surv |
|---|---:|---:|---:|---:|---:|---:|---:|
| `20q` (`20Fe + 0S`) | `184,756` | `24` | `0.0000 / 0.0000` | `2.624` | `544 s` | `216 / 288` | `91.1% / 88.3%` |
| `24q` (`20Fe + 4 μ₃-S`) | `2,704,156` | `40` | `0.0024 / 0.0109` | `3.248` | `924 s` | `360 / 480` | `85.7% / 81.3%` |
| `28q` (`20Fe + 8 S`) | `40,116,600` | `56` | `0.0187 / 0.1607` | `4.407` | `1,475 s` | `504 / 672` | `80.5% / 74.9%` |
| **`32q` (`20Fe + 12 μ₃-S`)** | **`601,080,390`** | **`72`** | **`0.1346 / 0.1923`** | **`4.966`** | `1,910 s` | **`648 / 864`** | **`75.7% / 69.0%`** |
| **`36q` (`20Fe + 16 S`)** | **`9,075,135,300`** | **`88`** | **`0.2507 / 0.1674`** | **`4.957`** | `2,297 s` | **`792 / 1,056`** | **`71.1% / 63.5%`** |

At **`32q–36q`** (`t = 2.5–4.0`), exact statevector is infeasible (`601M–9.08B` dim), classical TDVP `M = 128 → 256` drift (`0.135–0.251`) is **`3×–5×` larger than `Helios-1`'s `~0.05` shot SE**, and 0-SWAP native `ZZPhase` circuits retain **`~71%–76%`** projected `S_z=0` survival—making `32q–36q` cubane spin+ligand dynamics the strongest candidate for a future user-authorized `Helios-1` experiment (after benchmarking `M = 512` and a second classical method).

---

## Helios-1 follow-up on 2 December 2026

All 11 follow-up jobs finished. N₂ used 2,484.36 hardware HQC for 26,400 shots. The cubane used 367.28 hardware HQC for 400 shots. The total was **2,851.64 hardware HQC**, plus **110.30 emulator HQC** for preflight checks. Across Tracks A–C and this follow-up, 29 hardware jobs used 4,736.24 HQC. [N₂ receipts](../results/helios1_pathways_n2_followup/n2_receipts.json) · [Cubane receipts](../results/helios1_pathways_n2_followup/fe_receipts.json)

| Question | Observation | Proposed next step |
|---|---|---|
| Can we get an accurate N₂ energy with a short circuit? | At 2.00 Å, fitting a state to the measurements gave an energy 0.78 mEh above the exact four-orbital answer. The direct measurement was 4.55 ± 2.46 mEh above it. | Keep this six-configuration model as an accuracy check. A second bond length would test reproducibility. |
| Is N₂ error detection worth the extra hardware time? | In the deeper circuits, the encoded run reduced the estimated error by 9.74 ± 5.23 mEh. It cost 1,605.72 HQC versus 638.04 HQC for the ordinary run. | Use the archived shots to estimate what each approach can resolve at equal cost before funding a repeat. |
| Which connections affect the spin on iron atom 3? | In the 20-spin cubane model at time 4.0, adding four Fe2–Fe3 connections lowered the Fe3 spin by 0.381 ± 0.082 relative to the Fe1–Fe2 control. The prediction was 0.390. | The second time point is a dynamics check. Both current circuits can already be simulated exactly on a workstation. |

The ± values are one standard error from shot statistics. The cubane time points use the model's dimensionless units. [N₂ measurements](../results/helios1_pathways_n2_followup/n2_hw_analysis.json) · [N₂ reconstruction](../results/helios1_pathways_n2_followup/n2_hw_reconstruction.json) · [Cubane measurements](../results/helios1_pathways_n2_followup/fe_hw_analysis.json) · [Cubane predictions](../results/helios1_pathways_n2_followup/fe_design.json)

### Can hardware improve the best classical energy?

A local classical replay took 0.07 seconds to read the N₂ integrals and solve the four-orbital model. Exact evolution of both cubane circuits took 2.54 seconds and gave Fe3 values of 0.220365 and 0.610259. These are single-run timings after Python imports. The cubane replay measures spin dynamics. The separate full electronic-energy test lowered the classical energy by only 2.65 × 10⁻¹¹ Eh on adding one hardware-selected state. [Cubane energy comparison](../results/helios1_pathways_n2_followup/checkpoint_ritz.json)

**First test completed at zero additional HQC.** Each half of the archived Helios-1 measurements and a classical selected-CI calculation proposed eight configurations. Each arm kept the four with the strongest coupling to the part of the Hamiltonian action missed by the same saved DMRG state. The largest energy gain was 0.340 nanohartrees, below the preset threshold of 10 nanohartrees. The hardware proposals performed slightly worse than classical on one half and slightly better on the other. The pilot did not meet the criterion for a paid repeat. [Matched results](../results/cubane_multispace_pilot_20261202/result.json) · [Saved benchmark and literature comparison](../results/audits/4fe4s_m3c_flagship_12_34_m3000_CERT.md)

### Where to use Helios-1 next

1. **Measure how spin moves through 4Fe–4S.** Keep the same 20-spin model, initial state and two equal-gate circuits. At model time 2.5, the saved prediction for Fe3 is 0.571 with the Fe1–Fe2 connections and 0.423 with Fe2–Fe3. The predicted difference is +0.148, smaller than the +0.390 predicted at time 4.0. The earlier hardware time series used a different circuit. This paired measurement would test a prediction fixed before seeing its data. At 200 shots per circuit the time-4 standard error was 0.082. If that variance carries over, about 550 shots per circuit would give a standard error near 0.049 at time 2.5. This is a planning estimate. Check the actual circuit cost and projected uncertainty together before scheduling. [Frozen circuit predictions](../results/helios1_pathways_n2_followup/fe_design.json) · [Measured variance](../results/helios1_pathways_n2_followup/fe_hw_analysis.json)
2. **Find a dynamics question where hardware could add information.** The current model fits on a workstation. For a larger, chemically motivated model, add explicit iron–ligand degrees of freedom or additional exchange paths justified by the electronic Hamiltonian. Pick one measurable quantity, such as the Fe3 spin after a disturbance. Compare two independent classical predictions as accuracy settings increase, record runtime and memory, and check both methods against exact answers on smaller instances. Include the difference between the compiled circuit and the target dynamics as well as shot noise and hardware error. A hardware run becomes scientifically interesting if credible classical predictions disagree by more than the total measurement uncertainty and repeat measurements could distinguish them. Establishing a computational advantage would also require a resource comparison at matched accuracy. Trapped-ion experiments have used a similar strategy for larger spin lattices. [Primary dynamics study](https://www.nature.com/articles/s41586-026-10445-3)
3. **Use N₂ to measure the value of error detection per HQC.** The exact four-orbital solution lets us score each method directly. Use the archived basis measurements and billed costs to compare expected energy error and its spread at a common budget, accounting for discarded shots and circuit overhead. A second bond length can test reproducibility if the comparison favors encoding. The full 28-orbital ground-state curve is a separate benchmark. [N₂ results](n2/STATUS.md) · [Hardware receipts](../results/helios1_pathways_n2_followup/n2_receipts.json)
4. **Reopen ground-state sampling when the proposed configurations change the result offline.** Compare any new selector against the same classical starting state and slot count on held-out shots. Require a reproducible lowering beyond numerical uncertainty before pricing a hardware replication. For scale, published spin-adapted classical calculations reach −327.244733 Eh for the BS1 isomer and −327.247036 Eh for BS3. The latter is 6.99 mEh below our project reference. Keep 2Fe–2S as the exact small-system calibration for phase-sensitive measurements. [Matched pilot](../results/cubane_multispace_pilot_20261202/result.json) · [Published variational energies, supplement §4.1](https://arxiv.org/html/2601.04621v1) · [2Fe–2S phase measurement](../results/audits/track_a_real_helios1_CERT.md)

## Track A — Surgical Real Quantinuum `Helios-1` Hardware Verification *(COMPLETED — 1 Dec 2026, 2/2 `PASS`, `648.80 HQC`)*

Both circuits passed `Helios-1SC` and completed on **real 98-qubit $^{137}\text{Ba}^+$ `Helios-1` hardware** (`nexus.quantinuum.sg`, `target_region="us"`, Nexus project `qchem-track-a-helios1`, **`500` exact deduplicated shots each**; verified audit certificate: [`results/audits/track_a_real_helios1_CERT.md`](../results/audits/track_a_real_helios1_CERT.md)):

- **Saved Harvest & Verbatim Raw Archives:** `results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json` (`.tsv.gz` + deduplicated 500-shot `.npz` with SHA-256 hashes)
- **Offline Deterministic Re-Verifier:** `.venv\Scripts\python.exe scripts/hardware/harvest_track_a_helios1.py --from-archive`
- **Publication Figure:** `research/figures/track_a_real_helios1_hardware.{png,svg}`

| Track | Circuit / Qubits | Real **`Helios-1`** Job ID (Actual Cost) | Key Real-Hardware Result (`500` Exact Shots) | Status |
|---|---|---|---|---|
| **A1** | 72q `[4Fe–4S]` `frag4_sqdmrg_seed_72q` (`188` 2Q, `depth2q=24`) | **`5f665668-d0e7-480c-a24c-b08e01b357c8`** (**`330.90 HQC`**) | **`78.80%` (`394/500`)** `(27,27)` survival = **`8,383×` `ibm_kingston`** (beating even `Helios-2E`'s `74.0%`!); exact **`Fe1–Fe2 \| Fe3–Fe4`** pairing (`+8.57` vs `-8.66`, `-8.93`) | **`COMPLETED & PASS`** |
| **A2** | 40q `[2Fe–2S]` Zero-Ancilla `S+H` Y-quadrature (`228 RZZ + 3 CX`, `0` ancillas) | **`81865ee4-9afe-4f03-8151-628749019d2a`** (**`317.90 HQC`**) | **`2 Im(c_HF^* c_Dk) = +0.1180 ± 0.0208` (`5.68σ` detection vs zero!)**, `3.11×` contrast (`87/500` vs `28/500`, `72.5%` visibility), **`99.40%`** 20q core survival | **`COMPLETED & PASS`** |

### Forensic Parsing Note (Nexus Multi-Chunk Replay Audit)
Verbatim QIRResult v2.1 downloads for both `500`-shot real `Helios-1` jobs split across `2` `HEADER\tschema_id\tlabeled` chunks (`337 + 164` and `263 + 238`), with `chunk_2[0]` bitwise identical to `chunk_1[0]` (`501` raw shots). Our deterministic parser verifies bitwise equality and drops that single chunk-boundary replay duplicate to recover the exact `500` independent hardware shots.

---

## Track B — Real-Time Spin Dynamics & Dynamical Correlation Functions *(COMPLETED — Real `Helios-1` 4/4 `PASS`, `418.40 HQC`)*

- **Exact 20q ab-initio `[4Fe–4S]` quench (`scripts/track_b/exact_20q_fe4s4_spin_quench.py`):** Bipartite entropy across `Fe1–Fe2 | Fe3–Fe4` explodes `S_cut: 0.00 → 4.337 nats` (`> 4.057` static ground state), driving `M_req(ε=10⁻⁴)` from `1 → 744`.
- **Real Quantinuum `Helios-1` (`4/4` completed, `200` exact deduplicated shots/pt, `418.40` real HQC; [`bundle_a_tracks_bc_real_helios1_CERT.md`](../results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):** Exact 3-`ZZPhase` Heisenberg compilation (`0 CX, 0 SWAP`, unitary err `5.58 × 10⁻¹⁶`):
  - `t = 0.8` (`72 RZZ`): **`97.5%`** `S_z=0` survival, `MAE = 0.0297` (`49.88 HQC`)
  - `t = 1.6` (`144 RZZ`): **`89.5%`** `S_z=0` survival, **`MAE = 0.0271`** (`86.36 HQC`)
  - `t = 2.5` (`216 RZZ`): **`92.0%`** `S_z=0` survival, `MAE = 0.0437` (`122.84 HQC`)
  - `t = 4.0` (`288 RZZ`): **`88.5%`** `S_z=0` survival, `MAE = 0.0502` (`159.32 HQC`)
- **Artifacts:** `results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json`, `research/figures/track_b_real_helios1_spin_quench.png`.

---

## Track C — Early-FTQC Logical vs. Physical Qubit Chemistry on `Helios-1` *(COMPLETED — Stage 1 Kraus + Stage 2 Real `Helios-1` 12/12 `PASS`, `817.40 HQC`)*

- **Stage 1 Exact Kraus QKSD (`0 HQC`, `K=5, dt=0.75`):** Pinned QAT stretched `N₂` (`R = 2.00 Å`, `946fa3c8aff8`) `[5,7|6,8]` frontier (`-252.79 mEh` static correlation) shows break-even at `p₂* ≈ 6 × 10⁻³` and `3.47×` idealized mid-circuit QKSD suppression at `p₂ = 7.9 × 10⁻⁴`.
- **Stage 2 Real Quantinuum `Helios-1` Head-to-Head (`12/12` completed, `500` exact shots/basis, `817.40` real HQC; [`bundle_a_tracks_bc_real_helios1_CERT.md`](../results/audits/bundle_a_tracks_bc_real_helios1_CERT.md)):**
  - At `m = 0`, the physical circuit gave an energy 0.78 ± 6.69 mEh above exact. Its uncertainty exceeded the 1.6 mEh chemical-accuracy target.
  - `m = 3` Logical `[[4,2,2]] × 2` (`119–120` 2Q gates): Free terminal `ZZZZ`/`XXXX`/`YYYY` stabilizer post-selection (`92.8% / 88.0% / 87.4%` survival) removes **`+58.90 mEh`** (`+92.39 → +33.49 mEh`, **`2.76×` error cut**) and gives **`3.09×` lower error per 2Q gate** (`0.262` vs `0.810 mEh/2Q`). The difference from the ordinary circuit was unresolved in this first run.
- **Artifacts:** `results/hardware_bundle_a_helios1/bundle_a_physics_audit.json`, `research/figures/track_c_real_helios1_422_n2.png`.
