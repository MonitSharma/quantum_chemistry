# Audit Certificate: `n2` — `m1_u_equivalence_6geoms_1p10_3p00`

- **Verdict:** **PASS**
- **Scientific Label:** `CERTIFIED` (requested: `CERTIFIED`)
- **Author:** `@n2`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T04:40:39.876848+00:00` by `auditor`
- **Claim Summary:** Exact orthogonal orbital transform U tensor-level equivalence (< 1e-12 Eh) verified independently for 9/9 live->tracker QAT FCIDUMPs (U=I, 0.0 diff) and 6/9 Oct 6 D2h-NO geometries (1.10A, 1.20A, 1.50A orig & refined, 2.00A, 2.50A, 3.00A).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `live_to_qat_all_9_max_delta_eh` | `0.0` |
| `6geoms_worst_max_delta_h1_eh` | `2.31e-13` |
| `6geoms_worst_max_delta_eri_eh` | `6.29e-13` |
| `1.50A_refined_max_delta_eri_eh` | `1.22e-13` |
| `3.00A_max_delta_eri_eh` | `2.11e-15` |
| `max_orthogonality_error` | `1.33e-15` |
| `author_commit` | `swarm-n2-03280baf@4d23a81` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | 9/9 live->qat exact identity (0.0 Eh); 6/9 D2h-NO + 1.50A refined NO strictly pass: max|dh1|<=2.31e-13 Eh, max|dERI|<=6.29e-13 Eh, |dECORE|=0.0, max|U^TU-I|<=1.33e-15. All 9 local worktree and SMU u_matrices/*.npz SHA-256 hashes match bit-for-bit. |
| `gate_2` | State Retention | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_4` | Sector & Spin Purity | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | Pure classical algebraic reconstruction (74.9s author; 18.2s independent auditor replay on NUMA 3, 4 threads, <1 GiB RAM); 0 QPU submissions, 0 HQC. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_n2_m1_u_equivalence.py --canonical-status /home/hclau/quantum_chemistry_main/results/project_state/CANONICAL_STATUS.json --qat-dir /home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz --live-dir /home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz --d2h-campaign-dir /home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z --refined-150-dir /home/hclau/quantum_chemistry_main/results/n2_refined_no_20261006T104146Z/R1-50 --u-dir /home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices --output /home/hclau/swarm_runs/auditor/reports/n2_m1_independent_verify.json
```

## Auditor Notes

Scope strictly covers Gate 1 tensor equivalence for 9/9 live->tracker QAT pairs and the 6 geometries 1.10A-3.00A (plus 1.50A refined NO). Legacy Oct 6 short-bond geometries (0.80A, 0.90A, 1.00A) are audited separately in n2_m1_u_equivalence_legacy_0p80_1p00_CERT (FAIL). Gates 2-5 and 7-8 are N/A because Milestone 1 makes no new wavefunction/energy claim.
