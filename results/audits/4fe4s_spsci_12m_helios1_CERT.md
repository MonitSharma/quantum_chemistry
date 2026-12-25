# Audit Certificate: `4fe4s_spsci_12m_helios1_CERT`

- **Verdict:** **PASS** (FINAL COMPLETE — Tasks 1+2+3+4+5 including full 6-state `20.0M` scaling stretch & rebuilt QAT packet; **0.0 real `Helios-1` HQC**)
- **Scope:** `[4Fe-4S]` 72q SPSCI `3M` (13/13), `12M` headline + 10 matched shuffles + controls, `[[74,72,2]]` Iceberg diagnostic ([4fe4s_iceberg_74_72_2_diag_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/4fe4s_iceberg_74_72_2_diag_CERT.json)), and QAT packet v1 ([4fe4s_qat_packet.md](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/docs/submissions/4fe4s_qat_packet.md), [4fe4s_qat_packet.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/docs/submissions/4fe4s_qat_packet.json))
- **JSON Cert:** [4fe4s_spsci_12m_helios1_CERT.json](file:///c:/Users/monitsharma/Downloads/quantum_chemistry/results/audits/4fe4s_spsci_12m_helios1_CERT.json)
- **Real `Helios-1` HQC Added:** **0.0 HQC** (archived Dec 24 job `baec4515-c7f4-4959-838a-9391c104fcc6`: `337.20 HQC`, `384/500` valid, `1` chunk-0 dup dropped).

## Checks Passed

1. **12.0M Headline & Controls (`|dE|, |dE_P| <= 1e-8 Eh`, SHAs Verified):**
   - `g12M_helios1` (`cfa10c7e...c21c0c7c`): primary unprojected `E = -327.235483539256 Eh` (`dE = -1.42e-12`), companion projected `E_P = -327.238694654739 Eh` (`dEP = -5.17e-10`), `w = 0.127938`, `<S^2> = 6.878432`.
   - vs IBM/RIKEN (`-327.235076`): **`-0.408 mEh`** (`E`); vs PrOSCI 3M (`-327.23686`): **`-1.835 mEh`** (`E_P`); vs `1-det`: `-1.016 mEh`; vs `all-strings`: `+0.932 mEh`; vs our SU(2) DMRG `M=3000`: `+1.350 mEh` (`E_P`).
2. **All 10 Matched Orbital-Frequency-Preserving Shuffles:**
   - Every shuffle has verified `state_sha256`, `E`, `E_P`, `w`, `<S^2>`, `dE`. Matrix-free `shuf12M_5..9` match `check_projection.py` to **`|dE| <= 7.96e-13 Eh`**; legacy float32 `hbuild` `shuf12M_1..4` match to `<= 1.62e-9 Eh` (well inside `1e-8 Eh`).
   - Helios-1 beats **`10/10`** shuffles on all 4 metrics (`E`, `E_P`, `w`, `<S^2>`): exact one-sided rank **`p = 1/11 = 0.0909`**, `E` mean gap `+0.496 mEh` (`z=-2.94`, `t=9.30`, `p=3.27e-6`), `E_P` mean gap `+0.485 mEh` (`z=-3.18`, `t=10.06`, `p=1.71e-6`).
3. **13/13 `3M` Independent Projection Checks:** All `state_sha256` present, `|dE| <= 1.71e-9 Eh`, `|dE_P| <= 4.37e-11 Eh`.
4. **Scientific Integrity & QAT Packet Hygiene:** Unprojected `E` strictly separated from `E_P`; zero quantum advantage claim; honest disclosure that `4/10` shuffles beat IBM/RIKEN `E` and `10/10` beat PrOSCI `3M` `E_P`; strict separation of real `Helios-1`, `Helios-1E`, and `SelenePlus`.

## `20.0M` Scaling Stretch Final Complete (6/6 States, `|dE| <= 4.04e-12 Eh`)

- **`g20M_helios1`** (`4aee51b2ab14...`): `E = -327.236211077589 Eh` (`dE = +9.66e-13`, **`-1.135 mEh`** vs IBM/RIKEN SQD), **`E_P = -327.239354951830 Eh`** (**`-2.495 mEh`** vs PrOSCI `3M`, **`+40.0 µEh`** vs IBM/RIKEN `D=4000` SU(2) DMRG), `w = 0.132049`, `<S^2> = 6.629940`.
- **`g20M_full`** (`1fdfd366e103...`, classical `all-strings`): `E = -327.237289832250 Eh`, **`E_P = -327.240419785572 Eh`** (`dE = -4.04e-12`, **`-0.375 mEh`** below our `M=3000` SU(2) DMRG, **`-1.025 mEh`** below IBM/RIKEN `D=4000` DMRG).
- **`g20M_shuf{0,1,2}`:** Helios-1 beats **`3/3`** on both `E` (`+0.640 mEh` mean gap) and `E_P` (`+0.602 mEh` mean gap); `3/3` shuffles beat IBM/RIKEN `E` and PrOSCI `3M` `E_P` (honestly disclosed).
- **`g20M_refSD`** (`bccd28f04090...`): `E = -327.235118296515 Eh`, `E_P = -327.238265863558 Eh` (`dE = -2.84e-13`, Helios-1 leads `-1.093 / -1.089 mEh`).

## Resolved Note

- `docs/submissions/4fe4s_qat_packet.md` rebuilt with `## 5. Offline Scaling Stretch (20.0M Determinants, Matrix-Free, 0 New HQC)` and `scaling_stretch` populated in JSON.
