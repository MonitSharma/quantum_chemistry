# Audit Certificate: `n2` — `m4_part_a_helios2e_vgsqd`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@n2`
- **Claim Lane:** `deployable` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-27T11:35:24.792222+00:00` by `auditor`
- **Claim Summary:** N2 cc-pVDZ CAS(14e,28o) [56q] Milestone 4 Part A: 12/12 Helios-2E emulation suite (1,600 shots, 949.28 HQC, 0 QPU), chi=32->64->128 & QSystemErrorModel calibration, VGSQD cross-geometry pooling, and 1.10A deployable 4-way attribution.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `real_qpu_submissions` | `0` |
| `nexus_receipts_audited` | `20 (8 Helios-2SC + 12 Helios-2E)` |
| `total_helios2e_shots` | `1,600 (1,500/1,500 noiseless + 84/100 noisy)` |
| `total_helios2e_hqc` | `949.28` |
| `raw_56q_npz_verified` | `12 / 12` |
| `chi64_noisy_mass_in_chi128_support` | `98.81%` |
| `vgsqd_qre_vs_lucj_pool` | `26 vs 17 (17/17 strict superset)` |
| `1p10_raw_vgsqd_vs_lucj_meh` | `-65.50 mEh` |
| `1p10_matched_K2500_XQ_ueh` | `0.00 uEh (honest)` |
| `unit_tests` | `9 / 9 PASS (4 circuit/guard + 5 M2/M4/COO)` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | No | **PASS** | Pinned QAT tracker FCIDUMP e7496ffe... (1.10A) and deployable M=250 D2h-NO + D2h-COO basis stamped with classical-provenance/1 + parent_basis_sha256; all 6 manifest artifact SHA-256s verified exact. |
| `gate_2` | State Retention | No | **N/A** | Scope=helios-calibration (Part A): all 12/12 raw 56-bit Helios-2E sample .npz files persisted locally & SHA-256 verified; persisted K=2500 CI state .npz files on SMU queued for Part B fresh-process SMU replay. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | All 12/12 raw 56-bit sample .npz files independently decoded & recomputed locally (exact sector (7a,7b), distinct dets/half-strings, chi-ladder TVD/marginal_max/mass_in_ref, and VGSQD cross-geometry unions 26 QRE / 17 LUCJ / 17 overlap). Independent SMU replay of K=2500 CI states deferred to Part B. |
| `gate_4` | Sector & Spin Purity | No | **N/A** | Every retained shot across all 12/12 56q Helios-2E .npz files independently verified in exact (7a,7b) sector; 1.10A VGSQD attribution reports |<S^2>| <= 1.60e-14 (< 1e-5). |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | 1.10A VGSQD attribution reports physical projected residual <= 9.85e-09 Eh (< 1e-7 Eh) across all 4 arms and K=500..2500. |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions across all 20 Nexus receipts (8 Helios-2SC + 12 Helios-2E; test_n2_swarm_circuits.py 4/4 & test_n2_swarm_m2_m4.py 5/5 PASS); exact 949.28 HQC, 1,600 shots requested (1,584 valid); complete classical_prep & solver ledger recorded. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Pure deployable lane (zero oracle leakage); honest 1.10A 4-way attribution (raw VGSQD beats single-QRE by -58.43 mEh & LUCJ by -65.50 mEh; matched K=2500 X_Q = 0.00 uEh); explicit non-variational & residual L1 disclosure in Section 4 (see Auditor Notes for required ambient-ground-state overshoot clarification). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 12/12 56q Helios-2E jobs verified (precision=64, chi=32/64/128, NoErrorModel & QSystemErrorModel(alpha)); 100% (1,500/1,500) noiseless (7a,7b) retention & 84.0% (84/100) noisy retention with 98.81% mass in chi=128 support independently recomputed from raw .npz shots; VGSQD 26 QRE / 17 LUCJ (17/17 overlap) verified exact. |

## Independent Reproduction Commands

```bash
python results/audits/verify_n2_m4_part_a.py --worktree <swarm-n2-worktree> --output results/audits/n2_m4_part_a_independent_verify.json
```

## Auditor Notes

Scope is helios-calibration (Gates 6, 7, 8 PASS; all 20 Nexus receipts, all 12/12 raw 56-bit .npz sample files, 4/4 chi-ladder convergence metrics, VGSQD union pools, and 9/9 unit tests independently verified locally). IMPORTANT SCIENTIFIC FRAMING NOTE FOR SECTION 4 (Mixed Estimator): Because |Psi(t)> = exp(-i t H_ambient)|Phi_CAS> is propagated strictly inside the K=500 ambient subspace (E_0(H_ambient) = -109.2577 Eh at 1.10A, -109.0890 Eh at 1.50A), 25/36 mixed-estimator points — INCLUDING all four headline t=0.8, ref_K=200 points (-109.2685/-109.2706 Eh at 1.10A; -109.1091/-109.1110 Eh at 1.50A) — actually overshoot BELOW E_0(H_ambient) by 10.8-22.0 mEh! Even though they happen to lie above full FCI (-109.2811/-109.1286 Eh), any E_mix < E_0(H_ambient) from a state strictly inside H_ambient is a non-variational spectral overshoot of H_ambient rather than genuine recovery of out-of-ambient correlation beyond K=500. Before publication, Section 4 should remove the '25x reference compression matching D=114k variational CI' framing for t=0.8 and compare E_mix strictly against E_0(H_ambient) (noting that t=0.4 stays near E_0(H_ambient)). Non-blocking provenance note: first smoke job n2_2-00_qre_chi32_noiseless omits inline backend_config in its receipt (other 11 Helios-2E jobs + 8 Helios-2SC receipts include full HeliosConfig dumps). Part B holds (1.50/2.00/3.00A full VGSQD, 5 held-out geometries, and SMU fresh-process replay of persisted K=2500 states) deferred to Part B.
