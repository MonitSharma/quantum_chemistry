# Audit Certificate: `n2_early_ftqc_helios1e_CERT`

- **Verdict:** **PASS** (upgraded from `PASS_WITH_MINOR_NOTES` after all 3 minor notes verified resolved)
- **Scope:** `n2_closure` Track C — `[[4,2,2]]×2` multi-`R`, mid-circuit flagged checks (`QIRProfile.BASE`), Iceberg `[[8,6,2]]` `CAS(6e,6o)`, `56q` zero-ancilla `S+H` phase interference
- **Report:** [TRACK_C_EARLY_FTQC_REPORT.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/research/n2/quantum/TRACK_C_EARLY_FTQC_REPORT.md)
- **JSON Cert:** [n2_early_ftqc_helios1e_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/n2_early_ftqc_helios1e_CERT.json)
- **Real `Helios-1` HQC Added:** **0.0 HQC** (`run_track_c_helios1e.py` hard-locks `ALLOWED_DEVICES = {'Helios-1E', 'Helios-1SC', 'Helios-2SC'}`).

## Checks Passed

1. **Official `Helios-1SC` Quotes (`track_c_helios1e_manifest.json` + `track_c_future_helios1_blueprint.json`):**
   - `37/37` unique job IDs, `real_hardware: false`, `real_helios1_hqc: 0.0`, exact sum **`7,702.0 HQC`** (`bond_lengths`: 12 / `1,688.0`, `mid_circuit`: 18 / `4,713.0`, `iceberg`: 6 / `954.0`, `phase_56q`: 1 / `347.0`).
2. **Completed `SelenePlus` Receipts (`0.0 HQC`, `real_hardware: false`, `is_helios1e: false`):**
   - `bl_1-50_phys4q_Z` (`fdc4ed0e-...-16151`): raw TSV.gz SHA-256 `ed7a6e97...1a8` verified (`24` chunks, `9,692` OUTPUT lines -> `23` excess chunk-0 shots, `2,400` target shots).
   - `bl_1-50_enc422x2_Z` (`f5ba597c-...-6dbe`): raw TSV.gz SHA-256 `70133b00...753` verified (`12` chunks, `9,688` OUTPUT lines -> `11` excess chunk-0 shots, `1,200` target shots).
3. **Crossover Math & Exact Proofs:**
   - Exact formula `B* = 15.0 + (V_enc - V_phys) / (b_phys^2 - b_enc^2)` (`5.0 HQC` fixed cost × 3 bases) verified on Dec 2 real `Helios-1` anchor (`196.40 HQC`, exact match!) and all 6 local MC rows (`diff < 0.01 HQC`).
   - Iceberg `[[8,6,2]]` HQC/shot ratio verified (`1.866×`).
   - `56q` exact prediction verified (`2 Im = -0.782325`, `p+/p- = 0.0575`, `SNR@500 = 33.93σ`).
   - All Table 2 mid-circuit error numbers and Iceberg / `56q` MC values match `track_c_local_calibrated_noisy_sim.json`.
   - All 5 provenance layers cleanly separated; zero conflation of local MC or `SelenePlus` with `Helios-1E` or real `Helios-1`.

## Resolved Notes (All Verified)

1. `track_c_helios1e_manifest.json`: `device_label` now explicitly reads `Helios-1SC syntax/price checker ONLY (0.0 HQC; US Helios-1E frozen, 0 Helios-1E jobs run)` and all 37 quotes carry `status: "COMPLETED"`.
2. `track_c_selene_plus_manifest.json`: `suites.bond_lengths.1.50A.completed_jobs` populated with both exact `SelenePlus` receipts.
3. `TRACK_C_EARLY_FTQC_REPORT.md`: documents both `23` (`phys4q`) and `11` (`enc422x2`) chunk-0 duplicates stripped.
