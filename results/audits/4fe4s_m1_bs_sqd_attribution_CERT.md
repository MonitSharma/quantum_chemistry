# Audit Certificate: `4fe4s` — `m1_bs_sqd_attribution`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe4s4`
- **Claim Lane:** `classical-calibration` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T07:19:39.348862+00:00` by `auditor`
- **Claim Summary:** Full-pool BS-SQD attribution benchmark (REC vs REC_SHUF vs zero-sample PT2 H through K=2048, d=4,194,304) on [4Fe-4S] (ibm_kingston 1.766M rows) and [2Fe-2S] (ibm_fez 131k rows), plus Givens/Jastrow no-go and exact-FCI extrapolation bias audit.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `states_replayed_pass` | `21/21 (K=512, 1024, 2048 across 4Fe-4S & 2Fe-2S)` |
| `max_abs_replay_delta_eh` | `3.75e-12` |
| `max_abs_s2_delta` | `3.09e-13` |
| `max_physical_residual_eh` | `4.97e-08` |
| `4fe4s_K2048_REC_vs_SHUF_vs_H_mEh` | `52.107 vs 52.171+/-1.748 vs 128.231 (E_H=-327.209148 Eh)` |
| `4fe4s_K2048_S2_broken_symmetry` | `REC=8.086, H=8.469 (explicitly non-singlet)` |
| `2fe2s_K2048_err_vs_FCI_mEh` | `REC=7.799, SHUF=9.516+/-0.765, H=3.279 (S2=3.68)` |
| `real_qpu_submissions` | `0` |
| `hqc_spent` | `0` |
| `author_commit` | `swarm-fe4s4-13e1220d@22fd369` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | 2Fe-2S uses pinned canonical tracker FCIDUMP (bd6ef317... LF); 4Fe-4S uses pinned Zenodo BS-SQD deposit FCIDUMP (0b840102..., orthogonal equivalence to canonical QAT 4ef1d575... documented to 2.3e-14 Eh h1 / 3.9e-12 Eh ERI / 0.0 ECORE in PROVENANCE.md and transparently disclosed in Sec. 1). BS-UHF MOs orthonormal: 2Fe-2S max 2.75e-14, 4Fe-4S max 1.90e-13 (< 1e-12). |
| `gate_2` | State Retention | Yes | **PASS** | All 21 endpoint wavefunctions (K=512, 1024, 2048; 9 for 4Fe-4S, 12 for 2Fe-2S) persisted on SMU (/home/hclau/swarm_runs/fe4s4/bs_sqd_attribution_v1/states/, SHA-256 recorded); records.jsonl matches bit-for-bit between worktree and SMU (d025f7ae...). |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | Independent fresh-process verification on SMU NUMA 3 (4 threads, 135.7s): (1) test_fe4s4_swarm_fast_uhf.py PASS (FastUHF == PySCF direct_uhf FCI & spin_square & SmallUHF < 1e-10); (2) independent SmallUHF matvec cross-check on retained K=512 states PASS (2Fe-2S dE=-2.84e-14, 4Fe-4S dE=-2.84e-13); (3) 21/21 states replayed PASS: max|Delta E_replay|=3.75e-12 Eh (< 1e-8), max|norm-1|=1.68e-14 (< 1e-8). Manuscript Sec. 4.1 & 4.2 tables verified digit-for-digit against records.jsonl. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | All 21 states strictly satisfy exact (N_alpha, N_beta, M_S=0) bit-count, bit-bounds, and uniqueness; exact UHF <S^2> verified (max|Delta S^2|=3.09e-13); zero spin penalty. Broken-symmetry spin contamination (4Fe-4S <S^2>=7.39-8.69; 2Fe-2S <S^2>=3.67-4.67) is accurately reported and explicitly highlighted as a deficiency of BS-UHF product spaces (NOT claimed as singlets). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | All 21 persisted selected-CI states pass physical projected residual gate (max ||Hc-Ec|| = 4.97e-08 Eh < 1e-7 Eh). Honestly reported as finite-K broken-symmetry selected-CI benchmarks (not full-space singlet ground states). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | 0 HQC / 0 QPU / 0 emulator submissions (offline re-analysis of open Zenodo pools 10.5281/zenodo.23064186). Complete SMU resource ledger in records.jsonl: 8,967.25s wall clock (NUMA 0, 12 threads), 3.322 GiB peak RSS; author replay 76.5s; independent auditor replay 132s. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Exemplary matched-control design: identical recovery code, equal product-space dimensions d=K^2 (K=64..2048), multi-seed bit-shuffled noise control (REC_SHUF) preserving per-shot (n_a, n_b), and zero-sample classical PT2 control (H), with zero oracle leakage. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
QCHEM_REPO_ROOT=/home/hclau/quantum_chemistry_main OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMBA_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/test_fe4s4_swarm_fast_uhf.py
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMBA_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_fe4s4_m1_attribution.py --repo-root /home/hclau/quantum_chemistry_main --fe4s4-scripts /home/hclau/swarm_runs/auditor/scripts --states-dir /home/hclau/swarm_runs/fe4s4/bs_sqd_attribution_v1/states --receipt-json /home/hclau/swarm_runs/fe4s4/bs_sqd_attribution_v1/replay_receipt.json --output /home/hclau/swarm_runs/auditor/reports/fe4s4_m1_independent_verify.json
```

## Auditor Notes

Scope note: All BS-UHF energies in this benchmark are intentionally broken-symmetry (M_S=0, <S^2> ~ 3.7-8.7) diagnostics of the published BS-SQD protocol, NOT singlet ground-state records (singlet benchmark on 4Fe-4S remains SU(2) DMRG -327.239575 Eh, <S^2>=1.5e-13). Publication-ready manuscript and figures verified.
