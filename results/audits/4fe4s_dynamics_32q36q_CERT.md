# Audit Certificate: `4fe4s_dynamics_32q36q_CERT`

- **Verdict:** **PASS** (FINAL COMPLETE — full `4/4` `32q` & `36q` `M=512` for both `TDVP v3` and independent `TEBD`, zero v1 leakage, **0.0 real `Helios-1` HQC**)
- **Scope:** `fe4s4_dynamics` — `[4Fe-4S]` `20q-36q` spin+ligand dynamics, Trotter error, independent `U(1)`-MPS TEBD, bridging-S ablation, `39/39` `Helios-1SC` quotes, `SelenePlus` point, local calibrated forecast
- **Report:** [SPIN_LIGAND_DYNAMICS_REPORT.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/research/4fe4s/quantum/SPIN_LIGAND_DYNAMICS_REPORT.md)
- **JSON Cert:** [4fe4s_dynamics_32q36q_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/4fe4s_dynamics_32q36q_CERT.json)
- **Real `Helios-1` HQC Added:** **0.0 HQC** (hard device locks verified in both `run_helios1_track_b_campaign.py` and `run_seleneplus_track_b_campaign.py`).

## Checks Passed

1. **SHA-256 Provenance & Zero v1 TDVP Leakage:** All 9 artifact SHAs in Report §8 verified exact match. `v1` untouched; `v2` SHA verified; `benchmark_fe4s4_spin_ligand_dynamics.py` uses `SymmetryTypes.SZ | SymmetryTypes.CPX`, `"cDCd"`, and `cutoff=0.0`; all `s_cut_max > 0.1` in `v3`.
2. **Exact Two-Time Identity & Trotter Error:** Verified `1.15e-14` (`20q`) and `9.28e-14` (`24q`).
3. **Independent Solver Divergence (`TEBD` vs `TDVP v2`, `M=256`, `t=4.0`):** `36q / 20q` divergence ratios verified exact (`958.47×` MAE, `854.40×` max), including the `36q` `Fe4` sign flip (`-0.0852` vs `+0.1708`).
4. **Bridging-S Ablation (`M=512`):** `32q` (`504 RZZ` matched): `0.87726` (`M=256->512` drift `0.00105`); `36q` (`648 RZZ` matched): `1.01635`.
5. **Cloud Receipts & Evidence-Layer Separation:**
   - `39/39` unique `COMPLETED` `Helios-1SC` quotes (`real_hardware: false`, exact sum `31,976.0 HQC`, trajectory `11,341.0 HQC`, `32q+36q` `9,495.0 HQC`, matches `future_helios1_blueprint.json`).
   - `1` completed `SelenePlus` job (`tb_20q_t0p8_s1`, `b95afaae-...-61ec`, `cost=0.0`, `real_hardware: false`, `is_helios1e: false`, raw SHA verified, `4` chunk-0 dupes stripped, `surv=96.4%`).
   - `4` `Helios-1E` attempts archived as `ERROR (code 1002)`, `cost=0.0`.
   - `local_calibrated_noisy_forecast.json` carries explicit `PROVENANCE_WARNING` (`real_hardware: false`, `nexus_emulator: false`); `32q` `14.39σ` / `36q` `16.11σ` verified.
   - `TDVP v3 32q M=512 t=0.80` checkpoint verified live (`3962.38s`, `1.496 GiB RSS`, `total_sz = 0.0`). No extrapolated `M=512/1024` entries.

## M=512 Final Complete Verification (`TDVP v3` `c2515ffb...627e` & `TEBD` `f055e023...bc93`)

- **`32q M=512` (4/4, `20,616.87s`, `1.511 GiB RSS`):** `t=4.00: [-0.486673, 0.920352, 0.271647, 0.177387]`, `S_max = 5.298` (`+0.332` vs `M=256`), `drift256→512 max = 0.12517`, `|TDVP-TEBD| M=512 max = 0.04538` (`MAE = 0.02546`).
- **`36q M=512` (4/4, `20,271.2s`, `1.534 GiB RSS`):**
  - `t=2.50`: `S_max = 3.894`, `drift256→512 max = 0.10148`, `|TDVP-TEBD| M=512 max = 0.07604`.
  - `t=4.00: [-0.331530, 1.298435, 0.214626, -0.040522]`, **`S_max = 5.533`** (`+0.576` nats vs `M=256`, **`e^S ≈ 252.9`**), `drift256→512 max = 0.11910`, `|TDVP-TEBD| M=512 max = 0.19982` (`MAE = 0.08424`), opposite `Fe4` sign (`-0.040522` vs `+0.023373`).
- `M=1024` honestly omitted (no extrapolated entries); all `|tot_Sz| <= 1e-6` (rounded); zero v1 leakage.
- `track_b_v3_consolidated_analysis.json` SHA-256 verified (`2f7e4ff6...5162`).

## Resolved Note

1. `SPIN_LIGAND_DYNAMICS_REPORT.md` §5 fixed: `32q weak4_ablated_s_orbs` now reads `[7,13,8,15]`, matching `bridging_s_ablation_converged.json` verbatim.
