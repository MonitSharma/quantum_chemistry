# Audit Certificate: `n2` — `m4_part_b2_final_9geoms`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@n2`
- **Claim Lane:** `deployable` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-28T01:12:36.799559+00:00` by `auditor`
- **Claim Summary:** N2 cc-pVDZ CAS(14e,28o) [56q] Milestone 4 Final (All 9/9 Geometries 0.80-3.00 A): Independent SMU fresh-process replay of all 18/18 persisted deployable VGSQD & classical-control states (K=2500 on 4 anchors, K=1500 on 5 held-out geoms), paired with certified 12/12 Helios-2E suite and 72-pt E_0(H_ambient)-benchmarked mixed estimator.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `author_commit` | `swarm-n2-03280baf@fb6cec6` |
| `states_replayed_on_smu` | `18 / 18 (all 9 geometries 0.80-3.00 A)` |
| `max_abs_delta_eh` | `3.27e-13` |
| `max_abs_s2` | `9.77e-15` |
| `max_residual_eh` | `3.83e-08` |
| `max_sc_diag_err` | `0.00e+00` |
| `total_helios2e_hqc` | `949.28` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | All 9/9 pinned QAT tracker FCIDUMP SHAs (0.80-3.00 A) verified exact against CANONICAL_STATUS.json; all 18/18 states verified deployable (oracle_used=False) with orthogonal U (max ||U^T U - I||=1.11e-15 < 1e-12) and independent ao2mo rotation. |
| `gate_2` | State Retention | Yes | **PASS** | All 18/18 persisted .npz states retained on SMU (/home/hclau/swarm_runs/n2/m4_vgsqd_final/states/) with bit-exact SHA-256 match against committed m4_replay_receipt_18states.json. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 18/18 states independently fresh-replayed on SMU NUMA 3 (8t, 180.69s): max|Delta E|=3.27e-13 Eh (< 1e-8), all raw_norm=1.0, outside_mask_norm=0.0, plus direct Slater-Condon diagonal spot check max_err=0.00e+00. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Every half-string across all 18/18 states independently verified in exact (7a, 7b, M_S=0) sector; exact singlet purity max|<S^2>|=9.77e-15 (< 1e-5). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | All 18/18 supports independently verified configuration-complete (spin_closed=True); physical projected residual max=3.83e-08 Eh (< 1e-7 Eh); all 95/95 solves & 72/72 mixed-estimator points verified digit-for-digit with explicit E_0(H_ambient) overshoot flagging (49/72 < E_0, 8/72 < M4000 ref). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions (12/12 unit & guard tests PASS); 8 Helios-2SC + 12 Helios-2E jobs = 1,600 shots / 949.28 HQC (0 extra shots/HQC for 5 held-out geoms); complete classical prep & solver ledger verified. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | 100% deployable lane (oracle_used=False on all 18 states); honest matched controls (X_Q = 0.00 uEh on 0.90/1.10/2.00/2.50/3.00 A; zero-shot raw VGSQD recovers -68.63 to -640.67 mEh below HF on 5 held-out geoms at 0 extra shots); honest COO-vs-NO crossover & #90 E_0(H_ambient) mixed-estimator framing verified. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 12/12 56q Helios-2E receipts, raw 56-bit .npz shots, chi=32->64->128 & QSystemErrorModel (84.0% survival, 98.81% mass in chi=128 support), and VGSQD 26-QRE/17-LUCJ pools already certified PASS in n2_m4_part_a_helios2e_vgsqd_CERT. |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_n2_m4_part_b1.py --repo-root /home/hclau/quantum_chemistry_main --state-dir /home/hclau/swarm_runs/n2/m4_vgsqd_final/states --qat-dir /home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz --output /home/hclau/swarm_runs/auditor_replays/reports/n2_m4_final_18states_independent_verify.json
```

## Auditor Notes

Completes 100% independent SMU Gate 1-8 certification of N2 Milestone 4 across all 9 geometries (0.80-3.00 A).
