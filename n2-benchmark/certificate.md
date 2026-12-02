# Audit Certificate: `n2` — `m2_full_9geoms`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@n2`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-28T02:49:07.334480+00:00` by `auditor`
- **Claim Summary:** N2 cc-pVDZ CAS(14e,28o) [56q] Milestone 2 Full 9-Geometry High-M SU(2) DMRG Classical Record Campaign: Independent SMU read-only fresh-process verification of all 9/9 geometries (M=5000 qat-direct at 0.80/0.90/1.00 A, remediating legacy Oct-6 PySCF AO-rebuild failure n2_m1_u_equivalence_legacy_0p80_1p00_CERT; M=6000 at 1.10-3.00 A).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `geometries_certified_on_smu` | `9 / 9 (0.80-3.00 A; completes 100% N2 M1-M4 SMU certification)` |
| `source_branch_commit` | `swarm-n2-03280baf@cc65c4f` |
| `0.80A_M5000_eh` | `-108.6659708433` |
| `0.90A_M5000_eh` | `-109.0626141866` |
| `1.00A_M5000_eh` | `-109.2323905507` |
| `1.10A_M6000_eh` | `-109.2811359973` |
| `1.20A_M6000_eh` | `-109.2685851421` |
| `1.50A_M6000_eh` | `-109.1285658446` |
| `2.00A_M6000_eh` | `-108.9852039094` |
| `2.50A_M6000_eh` | `-108.9642137349` |
| `3.00A_M6000_eh` | `-108.9615097473` |
| `max_orthogonality_err` | `1.33e-15` |
| `max_dh1_eh` | `2.31e-13` |
| `max_dg2_eh` | `6.29e-13` |
| `max_abs_delta_vs_worker_eh` | `2.84e-14` |
| `max_abs_delta_vs_polish_eh` | `1.56e-13` |
| `max_abs_s2` | `6.71e-16` |
| `max_abs_rdm1_trace_err` | `5.15e-14` |
| `audit_total_wall_s` | `5694.4` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | All 9/9 geometries (0.80-3.00 A) independently verified on SMU against pinned QAT FCIDUMP SHA-256s (exact match 9/9) and persisted orthogonal U matrices: max|U^T U - I|=1.33e-15, max|dh1|=2.31e-13 Eh, max|dg2|=6.29e-13 Eh (all < 1e-12 Eh), dECORE=0.0 across all 9/9. Remediates legacy Oct-6 short-bond (0.80/0.90/1.00 A) PySCF AO-rebuild failure (n2_m1_u_equivalence_legacy_0p80_1p00_CERT) via qat-direct down to 8.88e-16..2.66e-15 Eh. |
| `gate_2` | State Retention | Yes | **PASS** | All 9/9 high-M SU(2) DMRG MPS checkpoints retained on SMU (/home/hclau/swarm_runs/n2/m2_high_m/R*/scratch/) at M=5000 (0.80-1.00 A qat-direct) and M=6000 (1.10-3.00 A), verified read-only without mutating source checkpoints. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 9/9 MPS checkpoints independently reloaded in fresh read-only processes on SMU NUMA 3 (8t, total 5694.4s, peak RSS 9.05 GiB): max|Delta E vs worker replay|=2.84e-14 Eh, max|Delta E vs source polish|=1.56e-13 Eh (both << 1e-8 Eh), max|norm - 1|=2.11e-15 (<< 1e-8). |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Exact SU(2) singlet sector verified across all 9/9 geometries via independent MPO <S^2> and 1-RDM trace: max|<S^2>|=6.71e-16 (<< 1e-5), max|Tr(1-RDM) - 14.0|=5.15e-14. |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | Honest Gate-5 DMRG convergence bounds verified across all 9/9 geometries (results/n2_swarm/high_m/R*/convergence_bounds_gate5.json): genuine 2-site discarded weights (min dw=6.51e-09 > 1e-12) used exclusively for diagnostic extrapolation; 1-site zero-noise polish sweeps (dw ~ 1e-16) explicitly excluded from extrapolation; finite-M variational records labeled VALIDATED (not claimed exact FCI). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions, 0 HQC (purely classical SU(2) DMRG on SMU). Full per-stage worker wall times, core counts, and peak RSS recorded in results/n2_swarm/high_m/R*/{progress,replay}.json and research/n2/MILESTONE2_HIGH_M_REPORT.md (audit replay total 5694.4s, peak RSS 9.05 GiB on NUMA 3, 8t). |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Classical reference lane (classical-calibration) cleanly separated from deployable M4 pipeline; every geometry beats QAT HCI by -9.5 to -18.8 uEh and QAT HI-VQE by -64.7 to -281.0 uEh on exact U-equivalent Hamiltonians without oracle leakage. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 nice -n 10 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_n2_m2_r200.py --run-dir /home/hclau/swarm_runs/n2/m2_high_m/R<X-YY> --qat-fcidump /home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz/n2_<X-YY>_14e_28o.fcidump --expected-qat-sha256 <PINNED_SHA256> --threads 8 --stack-gib 16 --output /home/hclau/swarm_runs/auditor_replays/reports/n2_m2_R<X-YY>_independent_verify.json
```

## Auditor Notes

Completes 100% independent SMU full-claim certification of ALL 4 N2 milestones (M1, M2 9/9, M3 9/9, M4 9/9) with 0 defects and 0 real QPU submissions. Branch swarm-n2-03280baf@cc65c4f is cleared for merge into main. Historical legacy FAIL certificate n2_m1_u_equivalence_legacy_0p80_1p00_CERT is preserved unchanged as provenance; all 3 legacy short-bond geometries (0.80, 0.90, 1.00 A) are now independently verified PASS under qat-direct (max|dg2| <= 2.66e-15 Eh).
