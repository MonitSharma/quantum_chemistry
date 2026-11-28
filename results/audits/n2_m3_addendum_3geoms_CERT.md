# Audit Certificate: `n2` — `m3_addendum_3geoms`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@n2`
- **Claim Lane:** `oracle` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-28T01:12:36.781120+00:00` by `auditor`
- **Claim Summary:** N2 cc-pVDZ CAS(14e,28o) [56q] Milestone 3 Addendum: Independent SMU fresh-process verification of 3 short-bond (0.80, 0.90, 1.00 A) WP0.1 teacher-package/1 oracle states sourced from qat-direct M=5000 DMRG (completing 9/9 SMU-certified N2 WP0.1 teachers alongside n2_m3_wp01_teachers_6geoms_CERT).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `teachers_verified_on_smu` | `3 / 3 (completes 9 / 9 N2 WP0.1 teachers)` |
| `0.80A_energy_eh` | `-108.66095541106436` |
| `0.90A_energy_eh` | `-109.05656997453828` |
| `1.00A_energy_eh` | `-109.22527970228134` |
| `max_abs_delta_eh` | `8.53e-14` |
| `max_abs_s2` | `1.58e-18` |
| `max_residual_eh` | `7.82e-09` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | All 3/3 pinned QAT tracker FCIDUMP SHAs (0.80/0.90/1.00 A) match CANONICAL_STATUS.json; U matches M2 qat-direct U_qat_to_run (max_diff=0.00e+00 < 1e-14) and basis_identity exact. |
| `gate_2` | State Retention | Yes | **PASS** | All 3/3 sparse_npz teacher states retained on SMU (/home/hclau/swarm_runs/n2/m3_teachers/states/) with exact manifest source_sha256 match and WP0.1 load_teacher(..., verify_hash=True) verified. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 3/3 states independently fresh-replayed on SMU NUMA 3 (8t, 303.703s) via audit_state_replay.py: max|Delta E|=8.53e-14 Eh (< 1e-8), all raw norms=1.0. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | All 3/3 teachers verified in exact (7a, 7b, M_S=0) sector with exact singlet purity max|<S^2>|=1.58e-18 (< 1e-5). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | All 3/3 supports verified spin-closed (D=34,936..34,986) with physical projected residual max=7.82e-09 Eh (< 1e-7 Eh). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions, 0 HQC; classical export & validation wall/RSS recorded in manifests and MILESTONE3_WP01_TEACHERS_REPORT.md. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | All 3/3 teacher manifests explicitly tagged lane='oracle' (never leaked into deployable M4 pipeline); finite-D gap vs source DMRG (5.0-7.1 mEh) honestly disclosed. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_n2_m3_addendum.py --repo-root /home/hclau/quantum_chemistry_main --manifest-dir /home/hclau/swarm_runs/n2/m3_teachers/manifests --state-dir /home/hclau/swarm_runs/n2/m3_teachers/states --m2-dir /home/hclau/swarm_runs/n2/m2_high_m --output /home/hclau/swarm_runs/auditor_replays/reports/n2_m3_addendum_independent_verify.json
```

## Auditor Notes

Together with n2_m3_wp01_teachers_6geoms_CERT (1.10-3.00 A), all 9/9 N2 WP0.1 oracle teachers are now 100% independently SMU-certified.
