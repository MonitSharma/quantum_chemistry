# Audit Certificate: `4fe4s` — `m2b_spin_basin`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe4s4`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-28T04:03:25.527383+00:00` by `auditor`
- **Claim Summary:** [4Fe-4S] CAS(54e,36o) [72q] Milestone 2b Unbiased 3-Root State-Averaged SU(2) DMRG (SA-3, M=250->500->1000) Spin-Basin Audit: Read-only project check on the SMU server of 3x3 overlap orthonormality, fresh Rayleigh energies, full 2-RDM energy consistency, exact <S^2>, and pairwise Fe-Fe <S_A.S_B> establishing all 3 lowest singlets (0 to +15.15 mEh) in the Fe1-Fe2|Fe3-Fe4 double-exchange basin.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `source_branch_commit` | `swarm-fe4s4-13e1220d@397897f` |
| `root_0_rayleigh_eh` | `-327.2240273434` |
| `root_1_rayleigh_eh` | `-327.2096273432` |
| `root_2_rayleigh_eh` | `-327.2088759625` |
| `gap_1_0_mEh` | `14.4000` |
| `gap_2_0_mEh` | `15.1514` |
| `max_abs_delta_vs_recorded_eh` | `0.00e+00` |
| `max_rdm_minus_rayleigh_eh` | `1.99e-12` |
| `max_norm_err` | `1.78e-15` |
| `max_offdiag_overlap` | `6.66e-16` |
| `max_abs_s2` | `1.83e-13` |
| `all_3_roots_spin_basin` | `Fe1-Fe2 | Fe3-Fe4 (ferro intra-dimer +3.79..+3.81, AF inter-dimer -4.65..-4.71)` |
| `audit_wall_s` | `4215.8` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned LF FCIDUMP SHA-256 (4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53) exact match verified on SMU; unbiased Fiedler-ordered ER-localized basis (localized_basis.npz) independently verified orthonormal: max|U^T U - I|=3.89e-15 (<< 1e-12), zero pairing bias. |
| `gate_2` | State Retention | Yes | **PASS** | SA-3 MultiMPS (SA_KET) and all 3 split single-root SU(2) MPSs (ROOT_0, ROOT_1, ROOT_2) retained on SMU (/home/hclau/swarm_runs/fe4s4/spin_basin_audit_v1/scratch/) and independently audited via read-only copies. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 3 split roots independently reloaded in fresh read-only process on SMU NUMA 3 (8t, 4215.8s): max|Delta E vs recorded|=0.00e+00 Eh (exact 0.0 on all 3 roots), max|E_rdm - E_rayleigh|=1.99e-12 Eh (<< 1e-8), 3x3 overlap orthonormality max|norm-1|=1.78e-15, max|<i|j>|=6.66e-16. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Exact (27a, 27b) SU(2) singlet purity independently verified from full 2-RDMs on all 3 roots: max|<S^2>|=1.83e-13 (<< 1e-5), max|Tr(1-RDM) - 54.0|=2.70e-13. All 3 roots unambiguously in Fe1-Fe2|Fe3-Fe4 ferromagnetic-dimer basin (Fe1-Fe2=+3.8015/+3.7980/+3.7879, Fe3-Fe4=+3.8009/+3.8107/+3.7956, inter-dimer -4.65..-4.71). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | SA-3 ladder (M=250 -> 500 -> 1000) shows rock-steady excitation gaps within 0.41 mEh (+14.01 -> +14.33 -> +14.42 mEh and +14.89 -> +15.12 -> +15.17 mEh); finite-M shared-basis absolute energy shift and 2-site->1-site split-MPS shift (+0.33-0.35 mEh, preserving gaps to 0.02 mEh: +14.400 / +15.151 mEh) honestly disclosed. |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions, 0.00 HQC, 0 shots (100% classical SU(2) SA-DMRG). Complete classical ledger recorded in MILESTONE2B_SPIN_BASIN_AUDIT_REPORT.md and sa_basin_audit.json (worker: 40,047.4s total, 47.84 GiB peak RSS; project audit on the SMU server: 4215.8s on NUMA 3, 8t). |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Pure classical unbiased multi-root reference audit (classical-calibration lane, zero pairing-order bias, zero oracle leakage); independently corroborates the Fe1-Fe2|Fe3-Fe4 ground spin-coupling topology. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 nice -n 10 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_fe4s4_m2b_sa3.py --threads 8 --stack-gib 24 --output /home/hclau/swarm_runs/auditor_replays/reports/fe4s4_m2b_sa3_independent_verify.json
```

## Auditor Notes

Completes SMU Batch A (15/15 independent replays PASS, 0 defects, 0 active auditor jobs on SMU). Audit cert #17 overall; 4Fe-4S now has M1, M2b, M2c, and M3a verified by the project.
