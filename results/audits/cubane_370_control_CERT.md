# Audit Certificate: `cubane_370_control_CERT`

- **Verdict:** **PASS_WITH_MINOR_NOTES**
- **Target:** `results/cubane_370_hamiltonian_control_20261216/` + `scripts/hardware/cubane_370_hamiltonian_control.py`
- **Prior Helios-1 Job:** `5f665668-d0e7-480c-a24c-b08e01b357c8` (`new_hqc = 0`)
- **Audit Script:** [verify_cubane_370_control.py](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/verify_cubane_370_control.py)
- **JSON Cert:** [cubane_370_control_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/cubane_370_control_CERT.json)

## Checks Passed

1. **Input SHA-256 Provenance:**
   - Shots NPZ (`track_a1_fe4s4_72q_helios1_500shots_dedup.npz`): `2f4f5e8f...a097` (MATCH; `sum(counts) = 500`, `ref_count = 8`, `max_count = 8`, `370` particle-valid distinct spatial occupations).
   - FCIDUMP (`fe4s4_p2b.fcidump`): `ba283801...9d6f` (MATCH, identical raw and LF-normalized).
2. **All 18 Arm Artifacts (`A`, `B_K32`, `B_K64`, `C_occ_s0..s9`, `C_rand_s0..s4`):**
   - Every `occupation_sha256` matches its `.npz` file.
   - Every coefficient vector has `||c||_2 = 1` within `< 1e-12`, dimension `370`, distinct spatial occupations, `N_alpha = N_beta = 27`.
   - Every `C_occ_s*` shuffle exactly preserves all alpha and beta orbital occupation frequencies (`colsum=OK`).
   - Shared occupations verified: `A ∩ B_K32 = 27`, `A ∩ B_K64 = 29`.
   - All residuals across arms, ladder, and expansions are well below `1e-8 Eh` (max ladder residual `6.79e-11 Eh`, max expansion residual `5.45e-13 Eh`).
3. **Independent Fresh-Process Singlet Rayleigh-Ritz Re-Solve:**
   - `reference_singlet`: `-326.7743330798 Eh` (exact match).
   - `A`: `-326.8681042799 Eh` (`|dE| = 2.27e-13 Eh`, `res = 9.63e-14 Eh`, `|<c, c_arch>| = 1.000000000000`; vs archived `cubane_electronic_energy.json`: `|dE| = 2.27e-13 Eh`).
   - `B_K32`: `-326.9851383282 Eh` (`|dE| = 2.27e-13 Eh`, `res = 8.69e-14 Eh`).
   - `B_K64`: `-327.0114441605 Eh` (`|dE| = 1.14e-13 Eh`, `res = 1.81e-13 Eh`).
   - `C_occ_s0, s5, s8, s9`: all matched to `<= 3.41e-13 Eh`, `|<c, c_arch>| = 1.000000000000`.
   - `C_rand_s0`: `-325.3359745463 Eh` (`|dE| = 0.0`, `res = 0.0`).
4. **Statistical & Scientific Claims Audit:**
   - Exact lowering from reference singlet (`-326.774333 Eh`): `A = 93.77 mEh`, `B_K32 = 210.81 mEh`, `B_K64 = 237.11 mEh` (`B_K64 / A = 2.53×`).
   - At 370 dets, `B_K64` beats `A` by `143.34 mEh`; after matched EN-PT2 expansion, `B_K64` leads by `20.36 / 16.69 / 15.76 mEh` at `740 / 1480 / 3700`.
   - Honest negative result properly reported — zero overstated quantum advantage, classical work of arm B and unmatched expansion shuffles (`C_occ_s0..s2`) are both explicitly disclosed.

## Minor Notes (Non-Blocking)

1. `README.md` states reference singlet gap as `465.67 mEh`; exact value `1000 * (-326.7743330798459 - (-327.24004449465826))` is **`465.71 mEh`** (0.04 mEh typo).
2. `reference_check.txt` is an ad hoc follow-up (matching the 7 shuffles missing the reference determinant) with no saved `.npz` files for the 7 swapped-in shuffles. Arithmetic of the reported matched mean (`-326.7929 Eh`, gap `447.11 mEh`, best `426.89 mEh`, A lead `75.16 mEh` mean / `54.95 mEh` best) is consistent; if promoted to a headline paper table, persist those 7 `.npz` files and re-verify.
3. `fe4s4_p2b.fcidump` SHA-256 is `ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f` (both raw and LF-normalized).
