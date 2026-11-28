# Audit Certificate: `n2` — `m1_u_equivalence_legacy_0p80_1p00`

- **Verdict:** **FAIL**
- **Scientific Label:** `INVALID` (requested: `CERTIFIED`)
- **Author:** `@n2`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T04:40:39.878354+00:00` by `auditor`
- **Claim Summary:** Gate 1 tensor equivalence audit of legacy Oct 6 PySCF-rebuilt D2h-NO FCIDUMPs for short-bond N2 geometries 0.80A, 0.90A, and 1.00A against pinned QAT FCIDUMPs.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `0.80A_max_delta_eri_eh` | `3.874e-12 (FAIL)` |
| `0.90A_max_delta_eri_eh` | `3.289e-12 (FAIL)` |
| `1.00A_max_delta_eri_eh` | `6.271e-12 (FAIL)` |
| `root_cause` | `Basis-independent PySCF-vs-QAT ERI integral generation floor (~1.0-1.3e-12 Eh)` |
| `required_remediation` | `Rotate pinned QAT FCIDUMP directly by orthogonal U for Milestone 2 runs on 0.80A-1.00A (do not use PySCF-rebuilt integrals)` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **FAIL** | h1 (<=3.22e-13 Eh), ECORE (0.0), and U orthogonality (<=1.11e-15) pass, but max|Delta ERI| exceeds strict 1e-12 Eh gate on all 3 legacy Oct 6 files: 0.80A=3.874e-12 Eh (eig floor 1.19e-12), 0.90A=3.289e-12 Eh (eig floor 9.59e-13), 1.00A=6.271e-12 Eh (eig floor 1.33e-12). |
| `gate_2` | State Retention | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_4` | Sector & Spin Purity | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | Pure classical verification; 0 QPU submissions, 0 HQC. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | No | **N/A** | Not applicable (non-quantum milestone) |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Defects Blocking Certification

- gate_1: 0.80A qat->d2h_no: max |Delta ERI| = 3.874e-12 Eh >= 1e-12 Eh (basis-independent ERI supermatrix eigenvalue floor = 1.192e-12 Eh)
- gate_1: 0.90A qat->d2h_no: max |Delta ERI| = 3.289e-12 Eh >= 1e-12 Eh (basis-independent ERI supermatrix eigenvalue floor = 9.594e-13 Eh)
- gate_1: 1.00A qat->d2h_no: max |Delta ERI| = 6.271e-12 Eh >= 1e-12 Eh (basis-independent ERI supermatrix eigenvalue floor = 1.333e-12 Eh)

## Independent Reproduction Commands

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_n2_m1_u_equivalence.py --canonical-status /home/hclau/quantum_chemistry_main/results/project_state/CANONICAL_STATUS.json --qat-dir /home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz --live-dir /home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz --d2h-campaign-dir /home/hclau/quantum_chemistry_main/results/n2_d2h_no_campaign_20261006T034945Z --refined-150-dir /home/hclau/quantum_chemistry_main/results/n2_refined_no_20261006T104146Z/R1-50 --u-dir /home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices --output /home/hclau/swarm_runs/auditor/reports/n2_m1_independent_verify.json
```

## Auditor Notes

Author (@n2) accurately reported all_passed=false and correctly diagnosed the basis-independent PySCF-vs-QAT integral floor. This FAIL certificate is retained immutably to enforce that future Gate-1-certified runs on 0.80A, 0.90A, and 1.00A rotate the pinned QAT FCIDUMP directly rather than using the legacy Oct 6 PySCF-rebuilt integrals.
