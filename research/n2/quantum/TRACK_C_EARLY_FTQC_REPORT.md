# Track C: Early-FTQC Error Detection & 56-Qubit Phase Interference on $\mathrm{N}_2$

**Real `Helios-1` HQC spent in this workstream:** `0.00 HQC` (permanent project cap remains `5,073.44 HQC`, 30 completed real jobs).

## Provenance Classification (Strict Separation)

| Layer | Label | Source / Receipt | Hardware? |
| --- | --- | --- | --- |
| **(a) Archived real QPU anchor** | `REAL_HELIOS1_DEC2` | [`n2_equal_hqc_analysis.json`](../../../results/helios1_pathways_n2_followup/n2_equal_hqc_analysis.json) (`R = 2.00 Å`, `m = 3`, `638.04 HQC` equal budget) | **Yes (archived Dec 2, 0 new HQC)** |
| **(b) Cloud emulator receipts** | `SelenePlus` (`0.0 HQC`) | [`track_c_selene_plus_manifest.json`](../../../results/track_c_helios1e/track_c_selene_plus_manifest.json) (`2 COMPLETED` exact `StatevectorSimulator + HeliosRuntime + QSystemErrorModel` jobs; `41` halted/unwaited per `#29`) | No (`0.0 HQC`) |
| **(c) Official syntax & price quotes** | `Helios-1SC` (`0.0 HQC`) | [`track_c_helios1e_manifest.json`](../../../results/track_c_helios1e/track_c_helios1e_manifest.json) (**37/37 completed**) | No (`0.0 HQC` syntax/price check) |
| **(d) Exact mathematical proofs** | `EXACT_SV_QIR` | [`track_c_exact_verification.json`](../../../results/track_c_helios1e/track_c_exact_verification.json) (exact statevector, stabilizer, hook-error, QIR SHA-256) | No (exact linear algebra) |
| **(e) Calibrated local noisy MC** | `local_calibrated_noisy_sim` | [`track_c_local_calibrated_noisy_sim.json`](../../../results/track_c_helios1e/track_c_local_calibrated_noisy_sim.json) (exact gate-level Pauli-fault MC, **NOT** `Helios-1E` or `Helios-1`) | No (local NumPy MC) |

---

## 1. Suite A — `[[4,2,2]]×2` Equal-HQC Generalization Across the Dissociation Curve

Symmetry-paired active space `[5, 7, 6, 8]` ($\pi_x, \pi_x^* \mid \pi_y, \pi_y^*$, HF = $|1010\rangle$, $m=3$ Trotter steps, `Z/X/Y` transversal stabilizers, **matched X/Y cross-term symmetry estimator** matching Dec 2 `Helios-1`):

| $R$ (Å) | Correlation (mEh) | $|\langle \text{HF}|\text{FCI}\rangle|^2$ | Fit Err (mEh) | Exact `fid` | 2Q (`phys4q` / `enc422×2`) | `Helios-1SC` HQC/sh ratio | Bias `phys+N=2` → `enc+N_L=2` (mEh) | $B^*$ (HQC) | Provenance |
| --- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: | --- |
| **1.50** | `-107.6614` | `0.78977` | `0.03826` | `1.0` | `34 / 105` | `2.994×` | `+9.523 → +8.018` | `345.25` | `local_calibrated_noisy_sim` + `Helios-1SC` |
| **2.00** | `-252.7898` | `0.44444` | `0.56405` | `1.0` | `34 / 105` | `2.553×` | **`+9.952 → +6.562`** | **`196.40`** | **`REAL_HELIOS1_DEC2` (`75.4%` win @ `638 HQC`)** |
| **2.00** | `-252.7898` | `0.44444` | `0.56405` | `1.0` | `34 / 105` | `2.553×` | `+14.886 → +9.399` | `41.52` | `local_calibrated_noisy_sim` + Dec 2 pricing |
| **3.00** | `-465.8408` | `0.27210` | `0.00000` | `1.0` | `34 / 105` | `2.994×` | `+14.833 → +13.903` | `39.88` | `local_calibrated_noisy_sim` + `Helios-1SC` |

**Note on `2.00 Å` model calibration:** Uniform gate-level depolarizing noise ($p_{2q} = 7.9\times 10^{-4}$, $p_{1q}=5\times 10^{-5}$, $p_{\mathrm{ro}}=1.2\times 10^{-3}$) reproduces Dec 2 `Helios-1` survival (`92.3–94.5%` vs. real `92.8–95.6%`) but slightly over-penalizes small-angle `ZZPhase` gates in the physical arm (`+14.89` vs. real `+9.95 mEh`), yielding a more optimistic model $B^* = 41.52$ vs. real $196.4$ HQC. Across all three bond lengths, `[[4,2,2]]×2 + N_L=2` reduces bias relative to `phys4q + N=2` and exhibits a finite equal-HQC crossover budget $B^*$.

**Completed `SelenePlus` receipts (`0.0 HQC`, exact `StatevectorSimulator`):**
- `bl_1-50_phys4q_Z`: `job_id=fdc4ed0e-1b0f-4680-9240-cdcf04e16151`, `2400` exact deduplicated shots (23 chunk-0 duplicates stripped across 24 chunks), `0.0 HQC`.
- `bl_1-50_enc422x2_Z`: `job_id=f5ba597c-6c6e-48d7-8cc4-a2ba350e6dbe`, `1200` exact deduplicated shots (11 chunk-0 duplicates stripped across 12 chunks), `0.0 HQC`.

---

## 2. Suite B — Mid-Circuit Flagged Syndrome Checks vs. End-of-Circuit Post-Selection (`R = 2.00 Å`)

All mid-circuit `Measure + Reset` circuits compile cleanly to **`QIRProfile.BASE`** (`has_call_read_result=False`, `has_reset=True`) and pass official **`Helios-1SC`** compilation (0 errors):

### Exact Statevector Hook-Error Proof (`EXACT_SV_QIR`)
- Clean codeword preservation: all 8 `(check ∈ {ZZZZ, XXXX}) × (b0,b1 ∈ {0,1}^2)` tests achieve `P(syn=0, flg=0) = 1.000000000000` and codeword fidelity `= 1.000000000000`.
- Hook-error rejection:
  - `ZZZZ` check with mid-syndrome $Z_s$ fault $\to Z_2 Z_3$ ($Z_{L0}$): **unflagged detection `0.0`**, **flagged detection `1.0` (`P(syn=0, flg=1) = 1.0`)**.
  - `XXXX` check with mid-syndrome $X_s$ fault $\to X_2 X_3$ ($X_{L0}$): **unflagged detection `0.0`**, **flagged detection `1.0` (`P(syn=0, flg=1) = 1.0`)**.

### Official `Helios-1SC` Pricing (600 shots/basis) & Local Calibrated MC Bias (`local_calibrated_noisy_sim`)

| Depth | Mode | Qubits / 2Q | `Helios-1SC` HQC (`Z/X/Y`) | MC Error (`p₂=7.9e-4`) EOC → MID+EOC (mEh) | MC Error (`p₂=2.0e-3`) EOC → MID+EOC (mEh) |
| --- | --- | :---: | :---: | :---: | :---: |
| `m=3` | `none` | `8q / 105` | `167 / 168 / 168` | `+10.44` (EOC only) | `+21.46` (EOC only) |
| `m=3` | `unflagged` | `9q / 122` | `197 / 198 / 198` | `+13.10 → +10.10` | `+24.22 → +15.97` |
| `m=3` | `flagged` | `10q / 130` | `215 / 216 / 216` | `+11.79 → +10.20` | `+16.48 → +11.38` |
| `m=6` | `none` | `8q / 183` | `278 / 279 / 279` | `+28.45` (EOC only) | `+46.38` (EOC only) |
| `m=6` | `unflagged` | `9q / 217` | `338 / 339 / 339` | `+28.21 → +20.02` | `+51.75 → +33.49` |
| `m=6` | `flagged` | `10q / 233` | `372 / 373 / 373` | **`+25.37 → +19.27`** | **`+48.81 → +30.74`** |

---

## 3. Suite C — Iceberg `[[8,6,2]]` Full Triple-Bond `CAS(6e,6o)` $\mathrm{N}_2$ (`R = 2.00 Å`)

Encoding the full $\mathrm{N}_2$ triple bond `[4, 9, 5, 7, 6, 8]` ($\sigma_g, \sigma_u^*, \pi_x, \pi_x^*, \pi_y, \pi_y^*$, HF = $|101010\rangle$, `E_HF = -108.330583`, `E_FCI = -108.648444`, static correlation **`-317.8613 mEh`**, ansatz fit error `0.6481 mEh`) into the Iceberg `[[8,6,2]]` code compiles **all 15 `XX`, `YY`, and `ZZ` pair operators to weight-2 native gates** (`fid = 1.000000000000`) with **direct transversal `Z`, `X`, and `Y` readout (no cross-term symmetry estimator required)**:

- **Gate overhead:** `phys6q` = `51` 2Q gates (`depth_2q = 39`) vs. `iceberg862` = `97` 2Q gates (`depth_2q = 69`) — **`1.90×`**.
- **Official `Helios-1SC` HQC/shot ratio:** `phys6q` = `0.132–0.133 HQC/sh` (`163/165/165 HQC` for 1,200 sh) vs. `iceberg862` = `0.247–0.248 HQC/sh` (`153/154/154 HQC` for 600 sh) — **`1.866×`** (markedly lower than `2.55–2.99×` for `[[4,2,2]]×2`).
- **Local calibrated MC (`3,000` shots/basis, `local_calibrated_noisy_sim`):**
  - `p_2q = 7.9e-4`: `phys6q + N=3 PS` = `+14.73 ± 4.29 mEh` vs. **`iceberg862 + N_L=3 PS` = `+8.50 ± 4.35 mEh`** (`survival = 94.0% / 94.8% / 94.8%`).
  - `p_2q = 2.0e-3`: `phys6q + N=3 PS` = `+29.04 ± 4.43 mEh` vs. **`iceberg862 + N_L=3 PS` = `+23.39 ± 4.55 mEh`** (`survival = 86.2% / 87.8% / 88.6%`).

---

## 4. Suite D — 56-Qubit Zero-Ancilla `S+H` Y-Quadrature Phase Interference (`N2 14e,28o`, `R = 2.00 Å`)

Scaling the `[2Fe-2S]` Track A2 `40q` real-hardware protocol (`5.68σ`) to full 56-qubit deployable `M=250` NO $\mathrm{N}_2$ (`n2_2-00_dep_no_M250.npz`):
- Primary pair: `(i=25, a=8)`, `g2_iaia = 0.231026`, `theta = 0.55`; 4 disjoint spectator pairs (`10` active correlated orbitals across all `56` qubits, `0` ancillas).
- Circuit stats: `56` qubits, **`263` 2Q gates** (`190` `ZZPhase` dynamical phase gates), `depth_2q = 53`, QIR SHA-256 `143f5655...b9e4`.
- **Exact analytic = active-SV prediction (`EXACT_SV_QIR`):** `2 Im(c_HF* c_Dk) = -0.782326` (`p+ = 0.047751`, `p- = 0.830076`, constructive/destructive ratio `17.4×`, ideal `SNR @ 500 shots = 33.93σ`).
- **Official `Helios-1SC` quote:** **`347.0 HQC`** for `500` shots (`job_id=85b7ce52-8207-4594-8b5d-423abbbad2f2`).
- **Local attenuation forecast (`local_calibrated_noisy_sim`):** `f_tot = 0.760` $\implies$ `2 Im = -0.5942 ± 0.0250` (**`23.72σ @ 500 shots`**) at $p_{2q}=7.9\times 10^{-4}$; `17.07σ` at $p_{2q}=2.0\times 10^{-3}$.

---

## 5. Turnkey Future `Helios-1` Replay Blueprint

All 37 official `Helios-1SC`-quoted jobs (with QIR SHA-256 digests, `job_id`s, shot counts, exact quotes, and `+8%` `max_cost` caps) are archived in [`track_c_future_helios1_blueprint.json`](../../../results/track_c_helios1e/track_c_future_helios1_blueprint.json):

| Suite | Jobs | Total Quoted HQC |
| --- | ---: | ---: |
| Suite A (`[[4,2,2]]×2`, `1.50 Å` & `3.00 Å`) | `12` | `1,688.0` |
| Suite B (Mid-circuit `m=3,6` `none`/`unflagged`/`flagged`) | `18` | `4,713.0` |
| Suite C (Iceberg `[[8,6,2]]` `CAS(6e,6o)`) | `6` | `954.0` |
| Suite D (`56q` phase interference, `500 sh`) | `1` | `347.0` |
| **Total** | **`37`** | **`7,702.0`** |
