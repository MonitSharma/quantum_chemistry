# Supplementary Information — Audited Provenance, Protocols, and Full Tables

**Companion to:** [`MANUSCRIPT.md`](MANUSCRIPT.md)  
**Date:** 25 December 2026  
**Canonical Ledger:** [`results/project_state/CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json)

---

## S1. Permanent Real `Helios-1` Hardware Ledger (`30` Jobs = `5,073.44 HQC`)

Audited `PASS` in [`results/audits/zero_new_helios1_audit.json`](../../results/audits/zero_new_helios1_audit.json). Zero new real `Helios-1` jobs or HQC have been added since baseline initialization.

| Group | System | Completed Jobs | Real `Helios-1` HQC | Source Manifest |
|---|---|---:|---:|---|
| `track_a` (`A1` 72q `[4Fe–4S]`, `A2` 40q `[2Fe–2S]`) | `[4Fe–4S]` / `[2Fe–2S]` | 2 | `648.80` (`330.90 + 317.90`) | `results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json` |
| `bundle_a_track_b` (`20q` quench `t=0.8..4.0`) | `[4Fe–4S]` | 4 | `418.40` | `results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json` |
| `bundle_a_track_c` (`4q` vs `[[4,2,2]]×2`, `m=0,3`) | `N₂` | 12 | `817.40` | `results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json` |
| `followup_fe` (`Dec 2` Fe3 intervention + control) | `[4Fe–4S]` | 2 | `367.28` | `results/helios1_pathways_n2_followup/fe_receipts.json` |
| `followup_n2` (`Dec 2` `2.00 Å` `Z,X,Y`) | `N₂` | 9 | `2,484.36` | `results/helios1_pathways_n2_followup/n2_receipts.json` |
| `spsci_dec24` (`baec4515-c7f4-4959-838a-9391c104fcc6`) | `[4Fe–4S]` | 1 | `337.20` | `results/fe4s4_swarm/spsci_v1/helios1_500.json` |
| **Total Real `Helios-1` (Permanent Cap)** | **All 3** | **30** | **`5,073.44`** | **`zero_new_helios1_audit.json` (`PASS`)** |

**Strict Non-Real Provenance Separation:**
- `Helios-1E` noisy emulator: Track-4 `smoke_no_coh` (`ae85e591`, `16.184 HQC`), plus v1 baselines (`1c710184`, `5c391cd3`, `de70c574`).
- `Helios-2E` noisy emulator: Phase-1 M2/M4 `[2Fe–2S]` (`1,534.18 HQC`), M4 `N₂` (`949.28 HQC`), M3a `[4Fe–4S]` (`354.45 HQC`).
- `SelenePlus` (`0.0 HQC`, `real_hardware=false`, `is_helios1e=false`): Track B `tb_20q_t0p8_s1` (`b95afaae`), Track C `bl_1-50_phys4q_Z` (`fdc4ed0e`) and `bl_1-50_enc422x2_Z` (`f5ba597c`), Iceberg `sp_smoke_nocoh_10` / `sp_smoke_qsys_10`.
- `Helios-1SC` official quotes (`0.0 HQC`, syntax & pricing only): Track B `39/39` quotes (`31,976.0 HQC`), Track C `37/37` quotes (`7,702.0 HQC`), Iceberg `3` quotes (`c9ae6da4`, `ff25aa15`, `8330ccde`).
- Local calibrated Monte Carlo simulations: strictly labeled `real_hardware=false`, `nexus_emulator=false`.

---

## S2. Master Audit Certificate Index (December 25 Verification Wave)

| # | Certificate ID | Verdict | Real `Helios-1` HQC Added | Key Verified Gate / Digest |
|---|---|---|---:|---|
| 1 | `zero_new_helios1_audit` | `PASS` | `0.0` | `30` unique jobs = `5,073.44 HQC` |
| 2 | `cubane_370_control_CERT` | `PASS_WITH_MINOR_NOTES` | `0.0` | All 18 arms verified `≤ 3.41×10⁻¹³ Eh`; README typo `465.67 → 465.71 mEh` fixed |
| 3 | `4fe4s_iceberg_74_72_2_diag_CERT` | `PASS_WITH_MINOR_NOTES` | `0.0` | `12/12` exact p-values, `1.625×` HQC ratio, `n_gates=0` confound disclosed |
| 4 | `4fe4s_spsci_12m_helios1_CERT` | `PASS` | `0.0` | `13/13` `3M`, `12M` + `10/10` shuffles, **full 6-state `20M` (`|dE| ≤ 4.04×10⁻¹²`)**, QAT packet §5 verified |
| 5 | `4fe4s_dynamics_32q36q_CERT` | `PASS` | `0.0` | `9/9` SHA-256, `39/39` `Helios-1SC`, `TEBD M=512`, **full `4/4` `32q/36q` `TDVP v3 M=512` (`S_max=5.533`)** |
| 6 | `4fe4s_emo_dmrg_CERT` | `PASS` | `0.0` | `M=250/500/1000 v2` ladder, unitary invariants `≤ 1.14×10⁻¹³`, replay `5.68×10⁻¹⁴ Eh` |
| 7 | `n2_high_d_hybrid_CERT` | `PASS` | `0.0` | `24/24` `v2` + `8/8` `v3` (`D=9.5M`), `8/8` below HI-VQE, `|⟨S²⟩| ≤ 1.46×10⁻¹⁶` |
| 8 | `n2_early_ftqc_helios1e_CERT` | `PASS` | `0.0` | `37/37` `Helios-1SC` quotes (`7,702.0 HQC`), `2` `SelenePlus` receipts, `B* = 196.40 HQC` |

*(Plus the 20 prior Phase-1 & Phase-2 certificates in `results/audits/`, giving 28 independent audit certificates in total.)*

---

## S3. `[4Fe–4S]` `12.0M` `SPSCI` Complete Shuffle & Control Table

Full verbatim JSON: `results/fe4s4_swarm/spsci_v2/shuffles_12M_10_summary.json` and `docs/submissions/4fe4s_qat_packet.md`.

| State (`12.0M` dets) | `E` (`Eh`) [QAT Primary] | `E_P` (`Eh`) [Companion] | `w` | `⟨S²⟩` | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---|
| **`Helios-1` (384 valid shots)** | **`-327.2354835393`** | **`-327.2386946547`** | `0.127938` | `6.8784` | `cfa10c7e98d8` |
| `shuf0` (seed `20261224`) | `-327.2350256833` | `-327.2382376329` | `0.127161` | `6.9259` | `7215fafb8e5c` |
| `shuf1` | `-327.2347921926` | `-327.2380414084` | `0.126318` | `6.9837` | `76ed6b1eee0c` |
| `shuf2` | `-327.2348772021` | `-327.2381092197` | `0.126350` | `6.9814` | `320f05a29e8b` |
| `shuf3` | `-327.2352216440` | `-327.2384307826` | `0.127513` | `6.9041` | `09c1bdd90b6e` |
| `shuf4` | `-327.2350693258` | `-327.2382738851` | `0.127243` | `6.9203` | `68c85c99e99d` |
| `shuf5` (seed `2026122505`) | `-327.2349141837` | `-327.2381445323` | `0.126456` | `6.9733` | `0eeacd80f8ce` |
| `shuf6` (seed `2026122506`) | `-327.2346746182` | `-327.2379236559` | `0.125996` | `7.0052` | `0db103209de9` |
| `shuf7` (seed `2026122507`) | `-327.2351300590` | `-327.2383380009` | `0.127244` | `6.9203` | `1f73f398db58` |
| `shuf8` (seed `2026122508`) | `-327.2350913534` | `-327.2383010708` | `0.127439` | `6.9086` | `a34511b8a076` |
| `shuf9` (seed `2026122509`) | `-327.2350792688` | `-327.2382914030` | `0.127247` | `6.9198` | `21b29349112f` |
| `1-det` (`refSD`, no shots) | `-327.2344672405` | `-327.2376711143` | `0.126743` | `6.9513` | `73208ba979d9` |
| `all-strings` (no shots, classical) | `-327.2364151398` | `-327.2396223089` | `0.128868` | `6.8201` | `1a2cfa48380f` |

---

## S3b. `[4Fe–4S]` `20.0M` Matrix-Free `SPSCI` Scaling Stretch (6/6 Verified)

Full verbatim JSON: `results/fe4s4_swarm/spsci_v2/stretch_20M_summary.json` (`0.0` new real `Helios-1` HQC).

| State (`20.0M` dets) | `E` (`Eh`) [QAT Primary] | `E_P` (`Eh`) [Companion] | `w` | `⟨S²⟩` | `dE` (`Eh`) | State SHA-256 (prefix) |
|---|---:|---:|---:|---:|---:|---|
| **`Helios-1` (`384` valid shots)** | **`-327.2362110776`** | **`-327.2393549518`** | `0.132049` | `6.6299` | `+9.66e-13` | `4aee51b2ab14` |
| `shuf0` | `-327.2357136168` | `-327.2388679281` | `0.130800` | `6.7020` | `-1.25e-12` | `0712f07401ad` |
| `shuf1` | `-327.2354570833` | `-327.2386637649` | `0.129405` | `6.7933` | `+3.98e-13` | `09e6c2894c79` |
| `shuf2` | `-327.2355415917` | `-327.2387274431` | `0.129547` | `6.7840` | `+1.08e-12` | `8bd0c38c310c` |
| `1-det` (`refSD`, no shots) | `-327.2351182965` | `-327.2382658636` | `0.130297` | `6.7313` | `-2.84e-13` | `bccd28f04090` |
| **`all-strings` (classical)** | **`-327.2372898322`** | **`-327.2404197856`** | `0.133414` | `6.5489` | `-4.04e-12` | `1fdfd366e103` |

## S4. Complete `[4Fe–4S]` Givens EMO-DMRG Trade-Off & Invariant Table

From [`4fe4s_emo_dmrg_CERT.json`](../../results/audits/4fe4s_emo_dmrg_CERT.json):
- **Unitary invariants:** `|dTr(h1)| ≤ 1.14×10⁻¹³`, `|d||h1||_F| ≤ 2.84×10⁻¹⁴`, `|d||g2||_F| ≤ 3.55×10⁻¹⁵`, `max|deig(h1)| ≤ 4.62×10⁻¹⁴`, `||U^T U - I||_∞ ≤ 4.44×10⁻¹⁵`.
- **Integral fill-in (`nnz(|g2| > 10⁻³)`):** `1.3248×` (`bipartite_local`), `1.4230×` (`bipartite_unconstrained`).
- **`M = 500` matched ladder:** `EMO` `1,905.1 s`, `13.008 GiB` vs `fixed_12_34` `1,627.6 s`, `13.685 GiB` (`wall 1.170×`, **`RSS -4.94%`**).
- **`M = 1000 v2`:** `7,596.7 s` (`-18.9%` vs flagship), transient `peak_rss = 53.022 GiB` (`settled VmRSS = 49.669 GiB`), `dw = 9.09×10⁻⁵` (`-5.6%`), `S_red_max = 2.2671`, `S_phys_max = 4.5134`, `total_fe_weight_per_center = [5.0, 5.0, 5.0, 5.0]`, `Fe_IPR = 0.9481`, `dimer_purity = 0.9966`.

---

## S5. Reproducibility Commands & Pending Optional Addenda

```powershell
# 1. Validate canonical state ledger & README mirrors
.venv\Scripts\python.exe scripts\certification\validate_project_state.py

# 2. Rebuild all four publication figures (PNG + PDF + SVG)
.venv\Scripts\python.exe scripts\plotting\generate_publication_figures.py
```

**All 8/8 Workstream Audits Are Complete (`PASS`).** Superseded Track B v1 TDVP is archived at `results/track_b_spin_dynamics/archive/spin_ligand_tdvp_results_v1_SUPERSEDED.json` (see `archive/README.md`).
