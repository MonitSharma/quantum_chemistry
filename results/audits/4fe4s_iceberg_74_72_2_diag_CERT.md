# Audit Certificate: `4fe4s_iceberg_74_72_2_diag_CERT`

- **Verdict:** **PASS_WITH_MINOR_NOTES**
- **Scope:** `fe4s4_spsci` Task 4 — `[[74,72,2]]` Iceberg `Helios-1E` X-check loss diagnosis & break-even model
- **Report:** [ICEBERG_74_72_2_XCHECK_DIAGNOSIS.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/research/4fe4s/hybrid/ICEBERG_74_72_2_XCHECK_DIAGNOSIS.md)
- **JSON Cert:** [4fe4s_iceberg_74_72_2_diag_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/4fe4s_iceberg_74_72_2_diag_CERT.json)
- **Real `Helios-1` HQC Added:** **0.0 HQC** (`encoded_diag.py` hard-locks `ALLOWED = ("Helios-1E", "Helios-1SC", "Helios-2SC")`).

## Checks Passed

1. **Raw Shot & Dedup Re-Verification (`nexus_encoded.parse` + `encoded_circuit.decode`):**
   - `smoke_no_coh` (`Helios-1E`, `real_hardware: false`, job `ae85e591-0117-469c-bbd5-df1d15ea3964`, `16.184 HQC`): raw SHA-256 `222acefd...97a2` matches; `20` shots (`0` dropped); `ghz=14, cat=20, X=16, Z=12, num=10, acc=7, acc_num=7, X|gczn=7/9`; median Hamming dist `X=1: 0.5`, `X=0: 9.0`, `num: 0.0`.
   - Prior v1 baselines re-verified from raw files: `enc_1E_50` (`[32,18]`, `1` dropped, `X|gczn=6/26`), `enc_echo_1E_50` (`[32,18]`, `1` dropped, `X|gczn=7/26`), `enc_echo_1E_ideal20` (`[20]`, `0` dropped, `20/20`).
   - Free `Helios-1SC` quotes verified (`quote_g0_20`: `17.0 HQC`, `quote_g0_50`: `34.0 HQC`, `quote_g47_20`: `22.0 HQC`, all `real_hardware: false`).
2. **Statistical Tests:** All 12 Fisher exact & binomial p-values in `fisher_tests.json` independently reproduced to `0.0` discrepancy (e.g., `binom(13,52,0.5)=4.10e-4`, `fisher_pX_smoke_vs_bare50=1.15e-4`, `fisher_pX_gczn_smoke_vs_combined=3.97e-3`, `fisher_usable_smoke_vs_bare=3.99e-2`).
3. **Break-Even & Coherent Phase Model:** `HQC_enc/HQC_bare = 1.625`, `1.625 * 0.768 = 1.248 > 1.0`, phase-inversion angles, and `50% / 70%` acceptance thresholds (`p2 <= 5.334e-4` / `1.266e-4`, `99.947%` / `99.987%` 2Q fidelity) reproduced exactly.
4. **Scientific Labeling:** `Helios-1E` is explicitly labeled noisy emulator everywhere; no conflation with real `Helios-1`; no overstated quantum advantage.

## Minor Notes (Non-Blocking)

1. `smoke_no_coh` varies both `coherent_dephasing` (`True -> False`) and `n_gates` (`94 -> 0`); the report discloses this confound honestly and archives free `Helios-1SC` quotes for the minimal 2-job follow-up.
2. In `breakeven_model.json`, `p_acc_ge_85pct` and `p_acc_ge_90pct` hit the `p2=1e-6` search floor because fixed SPAM (`p_init=1e-3, p_meas=2e-3` across 84 qubits) caps `p_acc_enc` at `~77.7%`. The markdown report properly omits those two rows.
