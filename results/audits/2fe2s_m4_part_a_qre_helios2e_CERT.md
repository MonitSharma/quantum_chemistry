# Audit Certificate: `2fe2s` — `m4_part_a_qre_helios2e`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe2s2`
- **Claim Lane:** `deployable` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-27T10:57:56.669617+00:00` by `auditor`
- **Claim Summary:** [2Fe-2S] Milestone 4 Part A: 8/8 Helios-2E chi=128 40q suite (435.68 HQC, 0 QPU), honest 2-iteration 4-arm sampling attribution (X_Q <= 0 vs 1-step Arm A), and 18/18 exact phase-sensitive mixed-estimator escape-hatch study.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `real_qpu_submissions` | `0` |
| `nexus_configs_audited` | `13` |
| `m4_helios2e_shots_recovered` | `800 / 800` |
| `m4_helios2e_hqc` | `435.68` |
| `m4_shots_npz_sha256_match` | `True` |
| `pooled_QRE_FULL4_noisy_survival` | `88.6% (443/500)` |
| `iter1_D25k_XQ_vs_A1s_meh` | `-0.293 +/- 0.015` |
| `iter2_coo_D25k_XQ_vs_A1s_meh` | `-0.523 +/- 0.070` |
| `mixed_estimator_exact_peak_dmrg_no_meh` | `+4.892 (sqdrift_t0p8, ref=10k)` |
| `mixed_estimator_exact_peak_coo_meh` | `+5.839 (sqdrift_t0p8, ref=252, 4.5x overlap)` |
| `phase_interference_helios2sc` | `PASS (unitary err 5.55e-17)` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | No | **PASS** | Pinned canonical [2Fe-2S] FCIDUMP bd6ef317... verified across all M4 Part A JSONs; dmrg_no_M500 and coo_from_dmrg_no bases already independently Gate-1 certified in 2fe2s_m1_dmrg_transition_CERT and 2fe2s_m3_coo_vs_dmrg_no_CERT. |
| `gate_2` | State Retention | No | **N/A** | Scope=helios-calibration (Part A): raw 8/8 Helios-2E shot arrays persisted & SHA-256 verified in m4_helios2e_shots.npz (6b9dacc6...). Production deployable singlet (interim 1.97M -> 6M -> 10M) vector/replay are null in Part A and explicitly deferred to Part B full-claim audit. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | Raw bitstring (15a,15b)+core ED survival & unique-det counts independently recomputed locally across all 8/8 M4 Helios-2E datasets (100% match). Independent SMU fresh-process Rayleigh replay of Part B production 10M singlet vector deferred to Part B. |
| `gate_4` | Sector & Spin Purity | No | **N/A** | All M4 Part A full5/4-arm CI diagnostics report exact singlet |<S^2>| <= 2.01e-15 (< 1e-5). |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | All M4 Part A full5/4-arm CI diagnostics report physical projected residual <= 9.45e-09 Eh (< 1e-7 Eh). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions across all 13 audited Nexus config dumps (4 Helios-2SC + 8 Helios-2E + 1 phase-interference Helios-2SC); exact M4 emulator ledger 800 shots, 435.68 HQC (M2 ucj_L2 reused at 0 extra HQC); classical COO prep 1,254.8s + solver ledger recorded. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Pure deployable lane (zero oracle leakage); honest 2-iteration 5-seed 4-arm attribution (X_Q <= 0 vs 1-step Arm A: -0.293 +/- 0.015 mEh Iter1, -0.523 +/- 0.070 mEh Iter2 at D=25k); all 18/18 mixed-estimator & 6/6 4-arm & 12/12 full5 report rows verified digit-for-digit. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 8/8 M4 Helios-2E jobs verified: HeliosConfig + MatrixProductStateSimulator(backend=auto, precision=64, chi=128, seed=None) + exact NoErrorModel / QSystemErrorModel(name=alpha), 100/100 shot recovery per job (800/800), 100% noiseless sector survival & 81%-96% noisy ED survival independently verified on m4_helios2e_shots.npz; zero-ancilla phase-interference unitary err=5.55e-17 + Helios-2SC PASS. |

## Independent Reproduction Commands

```bash
python results/audits/verify_fe2s2_m4_part_a.py --worktree <swarm-fe2s2-worktree> --output results/audits/fe2s2_m4_part_a_independent_verify.json
```

## Auditor Notes

Scope is helios-calibration (Part A: 8/8 Helios-2E chi=128 suite, raw shot bitstring/ED audit, 2-iteration 5-seed 4-arm attribution, and 18/18 exact mixed-estimator + Helios-2SC phase-interference audit). Explicitly deferred to Part B (NOT certified in Part A): (1) Interim production deployable hybrid singlet (D=1,966,080 -> 6M -> 10M) has vector=null and replay=null in Part A and awaits persisted .final.npz + fresh-process SMU replay; (2) Zero-ancilla phase-interference Helios-2E shot runs (task-923 noiseless + qsystem_noisy) are not yet committed in m4_helios2e_phase_sensitive_sc.json (helios2e_runs={}; line 9 of MILESTONE4_SPIN_ADAPTED_QRE_REPORT.md should be read as Helios-2SC + Part B pending Helios-2E receipts). Publication honesty note on Table 4 mixed estimator: reported +4.892 mEh / +5.839 mEh gains are exact infinite-shot statevector projections (non-variational); finite-shot measurement at top_k >= 1000 exhibits large naive Monte Carlo variance (||H Phi_ref||_1 ~ 935-4014 Eh, std ~ 0.6-24 Eh at 1k-20k shots in m4_mixed_estimator_*.json) and should be disclosed alongside the exact projection.
