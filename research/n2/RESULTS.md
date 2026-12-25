# N₂ dissociation results

## Certified Closure Additions (25 December 2026 — `0` New Real `Helios-1` HQC)

### Deployable `D = 9.5M` (`max_open = 12`) Hybrid Singlets (`PASS`, [`n2_high_d_hybrid_CERT.md`](../../results/audits/n2_high_d_hybrid_CERT.md))

Warm-started from `v2` (`D = 2.5M / 6.0M / 8.0M`; all `24/24` `v2` + `8/8` `v3` checkpoints passed `⟨S²⟩ < 1e-14` and `res < 1e-7 Eh`). **All 4/4 primary anchors × both arms lie strictly below QAT HI-VQE.** Honest attribution: `|X_Q| ≤ 0.008 µEh`.

| Geom | `vgsqd_pooled_qre` (`Eh`) | `classical_control` (`Eh`) | `Δ` vs HI-VQE (`µEh`) | `Δ` vs HCI (`µEh`) | `v2→v3` Drop (`µEh`) | `X_Q` (`µEh`) | `n_open=10 / 12` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1.10 Å` | `−109.28108746` | `−109.28108747` | **`−42.36`** | `+34.74` | `−50.3` | `−0.003` | `671,328 / 6,468` |
| `1.50 Å` | `−109.12846691` | `−109.12846691` | **`−46.71`** | `+80.09` | `−104.8` | `+0.001` | `731,808 / 12,012` |
| `2.00 Å` | `−108.98501105` | `−108.98501105` | **`−30.65`** | `+177.65` | `−254.0` | `+0.001` | `1,024,632 / 15,708` |
| `3.00 Å` | `−108.96134397` | `−108.96134398` | **`−115.27`** | `+152.23` | `−338.3` | `−0.008` | `1,407,924 / 35,112` |

### Early-FTQC Track C Blueprint (`PASS`, [`n2_early_ftqc_helios1e_CERT.md`](../../results/audits/n2_early_ftqc_helios1e_CERT.md))

- **`37/37` `Helios-1SC` quotes:** `7,702.0 HQC` total replay blueprint (`bond_lengths` 12 / `1,688.0`, `mid_circuit` 18 / `4,713.0`, `iceberg` 6 / `954.0`, `phase_56q` 1 / `347.0`; `0.0 HQC` spent).
- **`2` `SelenePlus` receipts (`0.0 HQC`, `real_hardware=false`, `is_helios1e=false`):** `bl_1-50_phys4q_Z` (`fdc4ed0e`, 24 chunks, 23 chunk-0 dups dropped) & `bl_1-50_enc422x2_Z` (`f5ba597c`, 12 chunks, 11 chunk-0 dups dropped).
- **Exact proofs:** `[[8,6,2]]` `CAS(6e,6o)` (`1.866×` HQC ratio), Chao–Reichardt mid-circuit flag (`0.0 → 1.0`), `56q` zero-ancilla `S+H` (`2Im = −0.782325`, `SNR@500 = 33.93σ`), exact crossover `B* = 196.40 HQC` matching Dec 2 real `Helios-1` to `0.00 HQC`.

## Swarm Campaign Results (2026-11-27/28): 9/9 High-M Classical Curve, 9/9 WP0.1 Teachers & 9/9 56q `Helios-2E` Hybrid Transfer

All 9/9 high-`M` classical SU(2) DMRG states (`0.80–1.00 Å` `--mode qat-direct` `M=5000`; `1.10–3.00 Å` `M=6000`) passed fresh-process Rayleigh replay (`|ΔE| <= 1.42e-13 Eh`, `|<S^2>| <= 6.71e-16`, `Tr(1-RDM) = 14.0`) and exact Gate-1 orthogonal `U` equivalence (`max|Δg2| <= 6.29e-13 Eh`, `0` HQC, `0` real QPU). Label: `VALIDATED` finite-`M` variational records (honest 2-site `dw > 1e-12` diagnostic bounds in `MILESTONE2_HIGH_M_REPORT.md`; NOT claimed exact FCI).

| R (Å) | Top `M` | Fresh Replayed Energy (Eh) | `Δ` vs QAT HCI (µEh) | `Δ` vs QAT HI-VQE (µEh) | Gate-1 `max|Δg2|` (Eh) | Replay `|ΔE|` (Eh) | `<S^2>` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.80 | 5000 (`qat-direct`) | `-108.6659708433` | -9.5 | -64.7 | `1.78e-15` | `4.26e-14` | `9.98e-17` |
| 0.90 | 5000 (`qat-direct`) | `-109.0626141866` | -13.8 | -80.5 | `8.88e-16` | `1.28e-13` | `7.04e-17` |
| 1.00 | 5000 (`qat-direct`) | `-109.2323905507` | -14.9 | -134.7 | `2.66e-15` | `1.42e-13` | `2.12e-16` |
| 1.10 | 6000 | `-109.2811359973` | -13.8 | -90.9 | `3.44e-13` | `1.14e-13` | `2.20e-16` |
| 1.20 | 6000 | `-109.2685851421` | -10.5 | -101.5 | `6.29e-13` | `0.00e+00` | `2.34e-16` |
| 1.50 | 6000 (refined-NO) | `-109.1285658446` | -18.8 | -145.6 | `1.22e-13` | `0.00e+00` | `4.16e-16` |
| 2.00 | 6000 | `-108.9852039094` | -15.2 | -223.5 | `1.55e-14` | `1.28e-13` | `6.71e-16` |
| 2.50 | 6000 | `-108.9642137349` | -14.6 | -184.4 | `1.29e-14` | `1.28e-13` | `-5.05e-16` |
| 3.00 | 6000 | `-108.9615097473` | -13.5 | -281.0 | `2.11e-15` | `1.42e-13` | `-5.45e-16` |

Full campaign reports:
- **Milestone 1 (Gate-1 `U` Equivalence):** [MILESTONE1_U_EQUIVALENCE_REPORT.md](MILESTONE1_U_EQUIVALENCE_REPORT.md) (`#10` PASS; `0.80–1.00 Å` remediated via `--mode qat-direct` in M2)
- **Milestone 2 (9/9 High-`M` SU(2) DMRG + Gate-5 Bounds):** [MILESTONE2_HIGH_M_REPORT.md](MILESTONE2_HIGH_M_REPORT.md)
- **Milestone 3 (9/9 WP0.1 Standardized Teacher Packages):** [MILESTONE3_WP01_TEACHERS_REPORT.md](MILESTONE3_WP01_TEACHERS_REPORT.md)
- **Milestone 4 (9/9 56-Qubit `Helios-2E` Spin-Adapted QRE, VGSQD Zero-Shot Transfer, D2h-COO & 72-pt Mixed Estimator; `0` real QPU, `949.28 HQC`, `18/18` fresh replays PASS):** [MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md](MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md)

---

Completed follow-up: 2026-10-05. Current replayed energies are −109.06261017679297 Eh (0.90 Å, M3000) and −108.96148285727604 Eh (3.00 Å, M2500). The 3.00 Å retained stability gate failed; no automatic M3000 escalation occurred. See the current review at `research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md` and canonical ledger. Earlier dated sections below remain historical.

## Current results: D2h + natural-orbital DMRG (6–7 October 2026)

All values are polished SU(2) DMRG states replayed in a fresh process (|Δ| ≤ 4×10⁻¹³ Eh), on
Hamiltonians checked against both the tracker and live FCIDUMPs. Label: VALIDATED (replayed
retained state); not converged in bond dimension.

| R (Å) | Energy (Eh) | M | − QAT HCI (µEh) | − QAT HI-VQE (µEh) | Last-step change (µEh) |
|---:|---:|---:|---:|---:|---:|
| 0.80 | −108.6659702759 | 4000 | −9.0 | −64.2 | −1.7 |
| 0.90 | −109.0626133982 | 4000 | −13.0 | −79.7 | −2.2 |
| 1.00 | −109.2323891319 | 4000 | −13.4 | −133.2 | −3.9 |
| 1.10 | −109.2811318364 | 4000 | −9.6 | −86.7 | −7.2 |
| 1.20 | −109.2685803068 | 4000 | −5.7 | −96.7 | −8.8 |
| 1.50 | −109.1285628783 | 5000 | −15.9 | −142.7 | −5.6 |
| 2.00 | −108.9851893105 | 4000 | −0.6 | −208.9 | −21.0 |
| 2.50 | −108.9642073810 | 4000 | −8.3 | −178.1 | −11.4 |
| 3.00 | −108.9615051153 | 4000 | −8.9 | −276.4 | −7.5 |

1.50 Å uses natural orbitals refined from a first D2h attempt (−109.1284142597 Eh, +132.7 µEh
above HCI; SUPERSEDED). Records: [server campaigns](../../results/server_campaigns_20261006/README.md).

## Previous anchor results (2026-10-02; superseded)

| Geometry | Retained-state energy (Eh) | Difference from recorded HCI (µHa) | Status |
|---:|---:|---:|---|
| 0.90 Å | -109.062606676067 | -6.2761 | M2500 completed; independent replay passed; fixed-M solver gate passed |
| 3.00 Å | -108.961482845823 | +13.3542 | M2500 interrupted after 21/24 sweeps; BEST state evaluated twice |

[Audit protocol, evidence and limitations](phase2/production/REFINEMENT_20261001_REVIEW.md). Both are finite-M retained-state results. Optimizer Ritz values are not interchangeable with retained-state expectation values. The 3.00 Å stage is incomplete; its best-sweep index and discarded weight are unknown. Exact ground-state and full-curve certification remain unestablished.

The sections below preserve historical calculations and replay failures. Their running/partial labels describe those archived snapshots, not current jobs. Historical optimizer energies are not independently verified retained-state bounds.

All tables use the accepted external classical HCI value at the same geometry as the reference for `Δ ref`. The programme does not yet have a single certified result across all nine geometries.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HCI, 0.80 Å, QAT issue 196 | -108.6659613 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 0.80 Å, QAT issue 123 | -108.6659061 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 0.90 Å, QAT issue 195 | -109.0626004 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 0.90 Å, QAT issue 122 | -109.0625337 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 1.00 Å, QAT issue 194 | -109.2323757 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 1.00 Å, QAT issue 121 | -109.2322559 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 1.10 Å, QAT issue 193 | -109.2811222 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 1.10 Å, QAT issue 120 | -109.2810451 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 1.20 Å, QAT issue 192 | -109.2685746 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 1.20 Å, QAT issue 119 | -109.2684836 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 1.50 Å, QAT issue 191 | -109.1285470 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 1.50 Å, QAT issue 118 | -109.1284202 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 2.00 Å, QAT issue 190 | -108.9851887 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 2.00 Å, QAT issue 117 | -108.9849804 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 2.50 Å, QAT issue 189 | -108.9641991 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 2.50 Å, QAT issue 116 | -108.9640293 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |
| HCI, 3.00 Å, QAT issue 188 | -108.9614962 | 0 | — | — | External selected CI | QAT record | Accepted classical reference |
| HI-VQE, 3.00 Å, QAT issue 115 | -108.9612287 | — | — | — | External hybrid | QAT record | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| DMRG / MPS HPC run, 3.00 Å | **−108.9614568676** | +0.039 | Optimizer value; retained bound unverified | No | M=2000 | 6h47m wall; 54.1 GiB RSS | Exploratory; live-hash run; replay −108.9614476662 |
| DMRG / MPS HPC run, 2.00 Å | −108.9851329122 | — | Optimizer value; retained bound unverified | No | M=2000 | 5h11m wall; 48.0 GiB RSS | Exploratory; live-hash run |

### Original production snapshots

These are the source `latest_variational_energy` values before independent
checkpoint replay. They are retained for provenance and are not the promoted
energies.

| Geometry | Latest energy (Ha) | QAT HCI (Ha) | Δ HCI (mHa) | M schedule | Status |
|---:|---:|---:|---:|---|---|
| 0.80 Å | -108.6659427338 | -108.6659613 | +0.0186 | 250–2000 | Partial |
| 0.90 Å | -109.0626017266 | -109.0626004 | -0.0013 | 250–2000 | Partial; replay required |
| 1.00 Å | -109.2323494552 | -109.2323757 | +0.0262 | 250–2000 | Partial |
| 1.10 Å | -109.2810850961 | -109.2811222 | +0.0371 | 250–2000 | Partial |
| 1.20 Å | -109.2685276493 | -109.2685746 | +0.0470 | 250–2000 | Partial |
| 1.50 Å | -109.1284768421 | -109.1285470 | +0.0702 | 250–2000 | Partial; completed |
| 2.00 Å | -108.9851329566 | -108.9851887 | +0.0557 | 250–2000 | Partial; completed |
| 2.50 Å | -108.9641089538 | -108.9641991 | +0.0901 | 250–2000 | Running |

### Retained-checkpoint replay results

The nine retained checkpoints were independently loaded and evaluated without
optimization sweeps. Hamiltonian, sector, and ordering checks passed for every
geometry. In this historical nine-checkpoint campaign, every source/checkpoint energy comparison fails the `1e-8 Ha`
match gate, so all results remain exploratory.

| Geometry | Replayed energy (Ha) | QAT HCI (Ha) | Delta HCI (mHa) | Source energy (Ha) | Match | Status |
|---:|---:|---:|---:|---:|---|---|
| 0.80 A | -108.6659408354 | -108.6659613 | +0.0205 | -108.6659427338 | FAIL | EXPLORATORY |
| 0.90 A | -109.0625994822 | -109.0626004 | +0.0009 | -109.0626017266 | FAIL | EXPLORATORY |
| 1.00 A | -109.2323403098 | -109.2323757 | +0.0354 | -109.2323494552 | FAIL | EXPLORATORY |
| 1.10 A | -109.2810750718 | -109.2811222 | +0.0471 | -109.2810850961 | FAIL | EXPLORATORY |
| 1.20 A | -109.2685163866 | -109.2685746 | +0.0582 | -109.2685276493 | FAIL | EXPLORATORY |
| 1.50 A | -109.1284588166 | -109.1285470 | +0.0882 | -109.1284768421 | FAIL | EXPLORATORY |
| 2.00 A | -108.9851195621 | -108.9851887 | +0.0691 | -108.9851329566 | FAIL | EXPLORATORY |
| 2.50 A | -108.9641580445 | -108.9641991 | +0.0411 | -108.9641662341 | FAIL | EXPLORATORY |
| 3.00 A | -108.9614475463 | -108.9614962 | +0.0487 | -108.9614566106 | FAIL | EXPLORATORY |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI, 3.00 Å | −108.9187268912 | +42.769 | Yes | No | K=10,000 | Not recorded | Current exploratory result |

## 4. Historical DMRG calculations

The 2.00 Å and 3.00 Å DMRG/MPS records are live-hash exploratory runs. They include sweep histories and resource metadata, but neither is converged or certified, and they do not establish a complete nine-geometry curve.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HI-VQE, 3.00 Å | −108.9612287 | +0.268 | Not established | Not established | External QAT result | Not recorded | Comparison point |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Certified production result | — | — | — | — | Nine-geometry family | — | Not established |

Certification is blocked until each geometry has matched Hamiltonian provenance, sector checks, reproducible output, and an independently replayable result.

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Geometry and matched-comparison pilots | — | — | — | — | Nine geometry-indexed Hamiltonians | Recorded only in campaign artifacts | HPC pilots complete; production baseline absent |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| No closed campaign promoted | — | — | — | — | — | — | No negative result is canonicalized yet |

Evidence: [canonical status](../../results/project_state/CANONICAL_STATUS.json), [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), [TrimCI result](../../results/weekend_budget_sqd/n2_3p00_k10k/result.json).
