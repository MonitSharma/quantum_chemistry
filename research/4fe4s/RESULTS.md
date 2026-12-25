# [4Fe–4S] results

All tables use the accepted external classical TrimCI value, `−327.175 Ha`, as the reference for `Δ ref`.

## 0. Certified Headline Results (25 December 2026 — `0` New Real `Helios-1` HQC)

| Result | Energy (`Eh`) | `Δ` vs TrimCI (`mEh`) | Verification / Cert |
|---|---:|---:|---|
| **Balanced-fragment `12_34` SU(2) DMRG `M = 3000`** | **−327.2400444947** | **−65.044** | `⟨S²⟩ = 2.96×10⁻¹⁴`, `dE = 6.25×10⁻¹³` ([`4fe4s_m3c_flagship_12_34_m3000_CERT.md`](../../results/audits/4fe4s_m3c_flagship_12_34_m3000_CERT.md)) |
| **Givens EMO-DMRG `M = 1000 v2` (`E_sw / E_ray`)** | **−327.23419908 / −327.23412737** | **−59.199 / −59.127** | `⟨S²⟩ = 0.0`, `dE = 5.68×10⁻¹⁴`, `−0.802 mEh` vs flagship `sw5` ([`4fe4s_emo_dmrg_CERT.md`](../../results/audits/4fe4s_emo_dmrg_CERT.md)) |
| **Givens EMO-DMRG `M = 500` (`E_ray`, matched ladder)** | **−327.22762915** | **−52.629** | `−1.234 mEh` & `RSS −4.94%` vs `fixed_12_34` (`dE = 5.68×10⁻¹⁴`) |
| **Givens EMO-DMRG `M = 250` (`E_ray`, `bipartite_local m1`)** | **−327.21891060** | **−43.911** | `−2.012 mEh` vs `fixed m1`, `Fe_IPR = 0.9481` |
| **`20.0M` classical `all-strings` (`E` / `E_P`)** | **−327.23728983 / −327.24041979** | **−62.290 / −65.420** | Matrix-free (`1fdfd366e103…`), **`dE=−4.04×10⁻¹²`**, **`−0.375 mEh`** vs our `M=3000` DMRG |
| **`20.0M` real `Helios-1` `SPSCI` (`E` / `E_P`)** | **−327.23621108 / −327.23935495** | **−61.211 / −64.355** | Matrix-free (`4aee51b2ab14…`), **`−1.135 mEh`** vs IBM/RIKEN, **`−2.495 mEh`** vs PrOSCI `3M`, **`+40.0 µEh`** vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles, **no QA claim** |
| **Real `Helios-1` 72q `SPSCI` `12.0M` (`E` / `E_P`)** | **−327.23548354 / −327.23869465** | **−60.484 / −63.695** | Dec 24 job `baec4515` (`337.20 HQC`, `384/500`), beats `10/10` shuffles (`p=1/11=0.0909`), **no QA claim** ([`4fe4s_spsci_12m_helios1_CERT.md`](../../results/audits/4fe4s_spsci_12m_helios1_CERT.md)) |
| Classical `all-strings` `12.0M` (`E` / `E_P`) | −327.23641514 / −327.23962231 | −61.415 / −64.622 | Same `12.0M` pipeline, zero shots (strictly below `Helios-1`) |
| `1-det` `12.0M` (`E` / `E_P`) | −327.23446724 / −327.23767111 | −59.467 / −62.671 | Same `12.0M` pipeline, zero shots |

**`20q–36q` Spin+Ligand Dynamics (`PASS`, [`4fe4s_dynamics_32q36q_CERT.md`](../../results/audits/4fe4s_dynamics_32q36q_CERT.md)):** Independent `U(1)`-MPS TEBD `M=512` vs `TDVP v2 M=256` diverges **`958.5×` MAE / `854.4×` max** (`36q/20q`, `t = 4.0`). Full `4/4` **`TDVP v3 M=512`** completed: `32q S_max = 5.298` (`|TDVP-TEBD| = 0.04538`) and **`36q S_max = 5.533`** (`e^S ≈ 253`, `|TDVP-TEBD| = 0.19982`, opposite `Fe4` sign `−0.0405` vs `+0.0234`). Bridging-S ablation `0.8773` (`32q`, `504 RZZ`) / `1.0164` (`36q`, `648 RZZ`); `39/39` `Helios-1SC` quotes (`31,976.0 HQC`), `SelenePlus` (`0.0 HQC`); v1 archived.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI, QAT issue 58 | −327.175 | 0 | Reported selected-CI reference | — | ~6.2×10⁷ determinants | Not recorded | Accepted external classical reference |
| SQD with circuit/orbital optimization, QAT issue 8 | −326.913 | +262.000 | Not established; projected | — | External hybrid | Not recorded | Accepted comparison point |
| HI-VQE, iteration 32, arXiv:2601.06935v2 Table 7 (Qunova + RIKEN) | −327.1757326 | −0.733 | Yes, variational subspace | No | 225,042,563 dets; ibm_kobe LUCJ, 72 q | 66,249 node-h, 1,920 Fugaku nodes | Best variational hybrid; not on QAT |
| HI-VQE var + PT2, same paper, Table 6 | −327.192762 | −17.762 | No; PT2 estimate | No | 225 M dets | — | Estimate |
| HI-VQE, Qunova press release 12 Nov 2026 | −327.2482 ± 0.0007 | −73.200 | No; extrapolated | — | "80 qubits" (72 + 8 connectors) | — | Unaudited claim; see [QUANTUM_COMPETITION.md](../QUANTUM_COMPETITION.md) |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO strict replay | −327.0427023212 | +132.298 | Yes | Yes, selected space | K=10,000 selected determinants | 3,716 s | Best variational project value |
| TrimCI with EN-PT2 | −327.0724849889 | +102.515 | No; PT2 estimate | No | K=10,000 selected determinants | Not recorded | Lower diagnostic; not a certificate |
| DMRG / MPS pilot | — | — | Yes, finite-M in principle | No | M=500 | Resource-limited | Not promoted |

### Lane A extension to M = 3,000, finished 9 October 2026 (replayed)

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SU(2) DMRG, ER-localized, lane A extended | **−327.2395754390** | **−64.575** | Yes; replay Δ 1e-13 | No; dw 5.5e-5 | M = 3,000 | 8.4 h sweeps + 3.1 h polish, 54 threads, 374 GiB | Best project energy; Fe1–Fe2 / Fe3–Fe4 |

### P2b, 8 October 2026 (replayed)

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SU(2) DMRG, split-localized NOs, ground-basin order | −327.2316745866 | −56.675 | Yes; replay Δ 1e-13 | No; dw 3.4e-5 | M = 1,000 | 1.2 h for M = 1,000, 18 threads, 48 GiB | Ground basin confirmed; 1.0 mEh below lane A at M = 1,000 |

### Spin basins P3, 7 October 2026 (replayed)

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SU(2) DMRG, Fe1–Fe2 / Fe3–Fe4 coupling | −327.2231060453 | −48.106 | Yes; replay Δ 3e-13 | No | M = 1,000 | about 1 h, 18 threads | Lowest of the three runs; ordering provisional (lane A, same coupling, is 7.4 mHa lower at M = 1,000) |
| SU(2) DMRG, Fe1–Fe4 / Fe2–Fe3 coupling | −327.2207234800 | −45.723 | Yes; replay Δ 6e-14 | No | M = 1,000 | about 1 h | +2.4 mEh |
| SU(2) DMRG, Fe1–Fe3 / Fe2–Fe4 coupling | −327.2180521515 | −43.052 | Yes; replay Δ 7e-13 | No | M = 1,000 | about 1 h | +5.1 mEh |
| SU(2) DMRG, split-localized NOs (P2, Fiedler) | −327.2245994635 | −49.599 | Not replayed (stopped) | No | M = 2,000 | 5.3 h, 36 threads, 155 GiB | 12.4 mEh above lane A; stopped |

### Server baseline P1, 6–7 October 2026 (replayed)

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SU(2) DMRG, ER-localized, lane A | −327.2369973766 | −61.997 | Yes; replay Δ 7e-13 | No; dw 8.0e-5 at M = 2,000 | M = 2,000 | 6.7 h for the M = 2,000 stage, 18 threads, 160 GiB | Gate G1 passed; superseded by M = 3,000 |
| SU(2) DMRG, ER-localized, lane B | −327.2203028327 | −45.303 | Yes; replay Δ 4e-13 | No; memory gate at M = 1,000 | M = 1,000 | 1.0 h for M = 1,000, 36 GiB | Likely different spin basin; P3 check running |

### Pre-run experiments, 6 October 2026 (exploratory, not replayed)

All on the live QAT FCIDUMP (`4ef1d575…`, LF bytes). Details: [prerun/README.md](prerun/README.md).

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SU(2) DMRG, ER-localized orbitals | **−327.2153355484** | **−40.336** | Yes (retained-state RDM energy −327.2152623) | No; M = 400, dw 2.7e-4 | M = 400 | 8.5 min per 4 sweeps, 10 threads, 7.5 GiB | Best project energy; not replayed |
| SU(2) DMRG, ER-localized orbitals | −327.1975392533 | −22.539 | Yes | No | M = 200 | 1.9 min | Exploratory |
| SU(2) DMRG, UHF natural orbitals | −327.1138083 | +61.192 | Yes | No | M = 400 | 11.4 min | Slower basis |
| SU(2) DMRG, canonical RHF, Fiedler order | −326.8244321 | +350.568 | Yes | No; trapped | M = 400 | 7.8 min | Dropped basis |
| SU(2) DMRG, canonical RHF, FCIDUMP order | −326.2111858 | +963.814 | Yes | No; trapped | M = 400 | 7.9 min | Dropped basis |
| Broken-symmetry UHF | −327.0898676859 | +85.132 | Yes, one determinant | Yes (SCF, stable) | 1 determinant | seconds | Verified by Slater–Condon to 3e-13 Ha |
| RHF | −326.5474154729 | +627.585 | Yes | Yes | 1 determinant | seconds | FCIDUMP orbitals are canonical RHF |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO strict replay, K=10k | −327.0427023212 | +132.298 | Yes | Yes, selected space | 10,000 selected determinants | 3,716 s | Replayable selected-space result |
| EN-PT2 diagnostic, K=10k | −327.0724849889 | +102.515 | No; PT2 estimate | No | 10,000 selected determinants | Not recorded | Exploratory; not a certificate |

## 4. DMRG calculations

The M=500 DMRG/MPS pilot is retained as a resource diagnostic. No converged energy is promoted in the canonical record.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SQD with circuit/orbital optimization | −326.913 | +262.000 | Not established | Not established | External QAT result | Not recorded | Comparison point |
| HI-VQE (Qunova + RIKEN, arXiv:2601.06935v2) | −327.1757326 | −0.733 | Yes | No | External paper result | 66,249 node-h | Best variational hybrid; 63.8 mEh above our M=3000 |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Strict selected-space replay | −327.0427023212 | +132.298 | Yes | Yes, selected space | K=10,000 | 3,716 s | Certified selected-space result; not full-CAS certification |
| Full-CAS production result | — | — | — | — | Full CAS | — | Not established |

The strict replay certifies the selected-space Rayleigh result, not the full-CAS ground-state energy. The PT2 value cannot serve as a one-sided variational certificate. The next gate is a scalable baseline with persisted vector, independent replay, residual, sector checks, and resource accounting.

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO K=10k | −327.0427023212 | +132.298 | Yes | Yes, selected space | 10,000 determinants; peak RSS about 36.4 GiB in residual study | 3,716 s | Classical-first hold |
| DMRG M=500 pilot | — | — | Yes, finite-M in principle | No | M=500 | Resource-limited | Diagnostic only |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| No closed campaign promoted | — | — | — | — | — | — | No separate negative result is canonicalized |

Evidence: [canonical status](../../results/project_state/CANONICAL_STATUS.json), [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), [strict selected-space certification](../../docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md), [TrimCI summary](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json).
