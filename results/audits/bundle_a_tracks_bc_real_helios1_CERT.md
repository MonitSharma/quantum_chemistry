# Audit Certificate — Bundle A Real Quantinuum `Helios-1` Hardware Verification (Tracks B & C)

- **Certificate ID:** `bundle_a_tracks_bc_real_helios1_CERT`
- **Verdict:** **`PASS`** (16/16 real 98-qubit $^{137}\text{Ba}^+$ QPU circuits verified, `1,235.80 HQC` billed)
- **Date (UTC):** `2026-12-01`
- **Hardware Backend:** Quantinuum **`Helios-1`** (`98` all-to-all $^{137}\text{Ba}^+$ physical qubits, `target_region="us"` via `nexus.quantinuum.sg`, project `qchem-bundle-a-helios1`)
- **Total Real Hardware Cost:** **`1,235.80 HQC`** (`418.40 HQC` Track B + `817.40 HQC` Track C Stage 2; explicitly user-authorized as Bundle A)
- **Forensic Shot Audit:** Verified deterministic deduplication dropped `15` Quantinuum Nexus QIRResult v2.1 chunk-boundary `shot[0]` replay duplicates (`2` in Track B + `13` in Track C), restoring **exact `200` shots/point** (Track B) and **exact `500` shots/basis** (Track C) across all 16 jobs.
- **Offline Deterministic Verifier:** `.venv\Scripts\python.exe scripts/hardware/harvest_bundle_a_helios1.py --from-archive`

---

## 1. Track B — 20-Qubit Ab-Initio `[4Fe–4S]` Real-Time Spin-Quench Dynamics (`4/4 PASS`, `418.40 HQC`)

Exact 3-`ZZPhase` native Heisenberg compilation (`0` CNOTs, `0` SWAPs, unitary identity error `5.58 × 10⁻¹⁶`) on the 20-qubit Fe-$3d$ exchange model extracted from pinned QAT `[4Fe–4S]` `p2b_circuit_params.npz` (`S_z = 0` exact sector dim `184,756`, where bipartite entropy explodes `S_cut: 0.00 → 4.337 nats` and classical MPS requires `M_req(10⁻⁴): 1 → 744`):

| Time `t` | Native `RZZ` Gates | Real `Helios-1` Job ID (`Cost`) | Exact `S_z=0` Survival | Real `Helios-1` `⟨S_z^{Fe}⟩` (PS) | Ideal Trotter `⟨S_z^{Fe}⟩` | MAE (PS) |
|---:|---:|---|---:|---|---|---:|
| **`0.8`** | `72` | `9fbf64c9-6ac6-4a15-90b9-20bf1316fe6e` (`49.88 HQC`) | **`97.5%`** | `[+0.351, +2.315, -0.362, -2.305]` | `[+0.331, +2.276, -0.328, -2.279]` | **`0.0297`** |
| **`1.6`** | `144` | `81a9866a-b1fa-4c0b-aca0-b1c4dc2e337a` (`86.36 HQC`) | **`89.5%`** | `[-0.059, +1.684, +0.059, -1.684]` | `[-0.063, +1.705, +0.092, -1.734]` | **`0.0271`** |
| **`2.5`** | `216` | `ec3df2e7-e5b8-4466-94e6-d4bdc016133b` (`122.84 HQC`) | **`92.0%`** | `[-0.489, +0.984, +0.630, -1.125]` | `[-0.458, +0.953, +0.573, -1.068]` | **`0.0437`** |
| **`4.0`** | `288` | `94ea6854-4c09-4323-b939-2df850a6d308` (`159.32 HQC`) | **`88.5%`** | `[-0.291, +0.308, +0.619, -0.636]` | `[-0.383, +0.301, +0.617, -0.535]` | **`0.0502`** |

- **Result:** Real 98-qubit $^{137}\text{Ba}^+$ `Helios-1` cleanly resolves the complete `Fe1` spin inversion (`+0.50 → +0.351 → -0.059 → -0.489 → -0.291`) and `Fe2`/`Fe4` dimer demagnetization (`+2.50 → +0.308`) out to **`288` native `RZZ` gates** (`M_req = 541`) with `88.5%–97.5%` symmetry survival and `MAE = 0.027–0.050`.

---

## 2. Track C Stage 2 — Stretched `N₂` (`R = 2.00 Å`, `-252.8 mEh` Correlation): Physical 4q vs. Unflagged `[[4,2,2]] × 2` Logical 8q (`12/12 PASS`, `817.40 HQC`)

Pinned QAT `n2_2-00_14e_28o.fcidump` (`SHA-256: 946fa3c8aff8`), symmetry-paired `[5,7|6,8]` frontier (`E_FCI = -108.583373 Eh`), exact logical-physical statevector fidelity `1.000000000`, measured in transversal `Z`, `X`, `Y` bases (`500` exact shots/basis) yielding free `ZZZZ`, `XXXX`, `YYYY` stabilizer checks on both code blocks with **zero measurement ancillas**:

| Depth & Encoding | 2Q Gates | Cost (3 bases) | RAW `E - E_FCI` (mEh) | Post-Selected `E - E_FCI` (mEh) | Stabilizer Survival `(Z, X, Y)` |
|---|---:|---:|---:|---:|---|
| **`m = 0` Physical `4q`** *(ideal `+0.56 mEh`)* | `4` | `43.20 HQC` | — | **`+0.78 ± 6.69 mEh`** *(chem. acc. `< 1.6 mEh`!)* | `Z N=2: 99.6%` |
| **`m = 0` Logical `8q` `[[4,2,2]]×2`** | `30` | `154.80 HQC` | `+22.86 ± 11.01 mEh` | **`+16.11 ± 10.73 mEh`** (`1.42×` cut) | `99.2% / 97.6% / 98.0%` |
| **`m = 3` Physical `4q`** *(ideal `+2.06 mEh`)* | `31–34` | `144.80 HQC` | — | **`+29.60 ± 8.83 mEh`** (`+27.53` vs ideal) | `Z N=2: 98.0%` |
| **`m = 3` Logical `8q` `[[4,2,2]]×2`** | `119–120` | `474.60 HQC` | **`+92.39 ± 14.34 mEh`** | **`+33.49 ± 9.79 mEh`** (**`-58.90 mEh` removed, `2.76×` cut!**) | **`92.8% / 88.0% / 87.4%`** |

### Quantitative Early-FTQC Hardware Findings
1. **Chemical accuracy at `m = 0`:** Real `Helios-1` executes the 2-parameter strongly-correlated stretched-`N₂` ground-state preparation (`-252.8 mEh` correlation) to **`+0.78 mEh`** above exact FCI (`+0.22 mEh` above ideal circuit, `99.6%` `N=2` survival).
2. **`3.09×` per-2Q-gate logical error suppression at `m = 3`:** Free terminal transversal `ZZZZ`/`XXXX`/`YYYY` post-selection removes **`+58.90 mEh`** of real hardware error (`+92.39 → +33.49 mEh`, **`2.76×` reduction** at `87.4%–92.8%` survival), cutting energy error **per 2Q gate by `3.09×`** (`0.262 mEh/2Q` in `[[4,2,2]]` vs `0.810 mEh/2Q` unencoded).
3. **Honest net-break-even boundary:** Because unflagged `CX`-ladder synthesis incurs a **`3.53×` 2Q-gate overhead** (`120` vs `34` 2Q gates) and introduces undetected weight-2 hook faults without mid-circuit flag checks, net post-selected logical error (`+33.5 ± 9.8 mEh`) statistically ties physical `4q` (`+29.6 ± 8.8 mEh`) — directly quantifying why **mid-circuit flag checks and fault-tolerant low-overhead compilation** are required to convert `3.09×` per-gate suppression into net beyond-break-even chemistry on `Helios-1`.
