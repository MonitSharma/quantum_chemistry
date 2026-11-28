# Audit Certificate: `2fe2s` — `m1_dmrg_transition`

- **Verdict:** **PASS**
- **Scientific Label:** `CERTIFIED` (requested: `CERTIFIED`)
- **Author:** `@fe2s2`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T08:23:50.525863+00:00` by `auditor`
- **Claim Summary:** Closed the open ordinary-DMRG 2-site -> 1-site 0.10-0.42 mEh transition audit (M=500 & M=1000, seeds 7 & 19; 4 retained MPS checkpoints per case = 16 independent replays): confirmed physical 2-site->1-site SVD truncation (+0.445-0.455 mEh at M500, +0.107-0.108 mEh at M1000) followed by strictly variational 1-site lowering (-0.050-0.060 mEh at M500, -0.009-0.010 mEh at M1000), zero software defect.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `verdict` | `AUDIT_CLOSED_PHYSICAL_TRUNCATION_CONFIRMED` |
| `checkpoints_replayed_pass` | `16/16 (4 cases x 4 stages)` |
| `max_abs_replay_delta_eh` | `2.84e-14` |
| `max_abs_s2` | `2.93e-15` |
| `M500_truncation_gap_meh` | `+0.4546 (s7), +0.4445 (s19)` |
| `M500_1site_conv_gain_meh` | `-0.0603 (s7), -0.0503 (s19)` |
| `M1000_truncation_gap_meh` | `+0.1066 (s7), +0.1081 (s19)` |
| `M1000_1site_conv_gain_meh` | `-0.0096 (s7), -0.0093 (s19)` |
| `variational_monotonicity_1site` | `4/4 TRUE` |
| `real_qpu_submissions` | `0` |
| `author_commit` | `swarm-fe2s2-e1130b84@4c6f81f` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned canonical 2Fe-2S FCIDUMP (bd6ef317... LF) verified against CANONICAL_STATUS.json; dmrg_no_M500.npz U orthogonal (2.55e-15 < 1e-12), basis_identity 5819fd73... exact match across all 4 cases. |
| `gate_2` | State Retention | Yes | **PASS** | All 16 MPS checkpoints (4 stages x 4 cases: PRE_1SITE, POST_1SITE_4SW, POST_1SITE_CONV, DIRECT_1SITE_CONV) persisted on SMU (/home/hclau/swarm_runs/fe2s2/m1_dmrg_transition/); replayed strictly from read-only temp copies. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | Independent fresh-process pyblock2 SU(2) MPO replay of all 16/16 retained MPS checkpoints on SMU NUMA 3 (4 threads, 384.3s): max|Delta E_replay|=2.84e-14 Eh (< 1e-8 Eh), max|norm-1|=2.78e-15 (< 1e-8). |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Exact SU(2) singlet sector (N_a=15, N_b=15, M_S=0) on all 16 MPSs; independent <S^2> MPO check max|<S^2>|=2.93e-15 (< 1e-5). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | Full dual-checkpoint 2-site vs 1-site transition audit passes Gate 5: discarded weights (~3.6e-4 M500, ~7.9e-5 M1000 -> ~2e-16 1-site), sweep stability, and strict variational monotonicity E(POST_1SITE_CONV) <= E(POST_1SITE_4SW) <= E(PRE_1SITE) verified across 4/4 cases. Finite-M energies honestly NOT claimed as ground-state limits. |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | 0 HQC / 0 QPU / 0 emulator submissions. Full SMU ledger recorded (12,671.8s opt, 282.7s author replay, 16.68 GiB peak RSS, 12t NUMA 3; orbital prep dmrg_no_M500 210.6s). |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Pure Hamiltonian-only deployable DMRG calibration (dmrg_no_M500.json, zero oracle leakage). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMBA_NUM_THREADS=4 nice -n 15 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_fe2s2_m1_m3.py --repo-root /home/hclau/quantum_chemistry_main --m1-dir /home/hclau/swarm_runs/fe2s2/m1_dmrg_transition --m3-dir /home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no --m3-json /home/hclau/swarm_runs/auditor/scripts/m3_coo_vs_dmrg_no.json --threads 4 --stack-gib 12 --output /home/hclau/swarm_runs/auditor/reports/fe2s2_m1_m3_independent_verify.json
```

## Auditor Notes

Closes the open 2-site -> 1-site 0.10-0.42 mEh transition audit from research/HYBRID_CAMPAIGN_20261106.md. Confirms zero software bug; the jump is physical 2-site -> 1-site SVD truncation to bond dimension M.
