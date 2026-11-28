# Audit Certificate: `n2` — `m3_wp01_teachers_6geoms`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@n2`
- **Claim Lane:** `oracle` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T06:31:35.974820+00:00` by `auditor`
- **Claim Summary:** Standardized WP0.1 teacher-package/1 (source_format=sparse_npz, lane=oracle) teacher packages for all 6 Gate-1-certified N2 geometries (1.10A, 1.20A, 1.50A refined M5000, 2.00A, 2.50A, 3.00A; D=34,954-34,994 spin-completed determinants).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `geometries_passed` | `6/6 (1.10A, 1.20A, 1.50A, 2.00A, 2.50A, 3.00A)` |
| `dimensions_spin_closed` | `34,954 - 34,994` |
| `max_abs_replay_delta_eh` | `1.14e-13` |
| `max_abs_s2` | `1.08e-16` |
| `max_physical_residual_eh` | `8.79e-09` |
| `max_raw_norm_error` | `5.55e-16` |
| `lane` | `oracle` |
| `author_commit` | `swarm-n2-03280baf@617058b` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | 6/6 pinned QAT tracker FCIDUMPs verified against CANONICAL_STATUS.json; U orthogonal and bit-exact vs Gate-1-certified M1 U matrices (max diff 0.00e+00); basis_identity exact match. |
| `gate_2` | State Retention | Yes | **PASS** | 6/6 persisted sparse .npz states exist on SMU (/home/hclau/swarm_runs/n2/m3_teachers/states/), SHA-256 matches manifest source_sha256, worktree vs SMU manifests match, load_teacher(verify_hash=True) verified. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | Independent fresh-process SparseHamiltonian Rayleigh replay on SMU NUMA 3 (4 threads, 871.2s total): max|Delta E_replay|=1.14e-13 Eh (< 1e-8 Eh); raw vector norm verified directly on Z[x] (max|norm-1|=5.55e-16 < 1e-8). |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Exact (N_alpha=7, N_beta=7, M_S=0) on every determinant, zero duplicates, max|<S^2>|=1.08e-16 (< 1e-5), zero penalty-eigenvalue smuggling. |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | 6/6 supports strictly spin-closed (D=34,954-34,994); max physical projected residual=8.79e-09 Eh (< 1e-7 Eh). Honestly labeled as finite-D diagnostic oracle teachers (8.2-15.1 mEh above source DMRG, not full-space limits). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | Classical export resource ledger recorded per geometry in manifests (export_wall_s, csf_extract_wall_s, peak_rss_gib ~0.56-0.59 GiB); 0 real QPU submissions, 0 HQC. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | All 6 manifests explicitly declare lane=oracle (derived from M4000/M5000 DMRG MPSs) with zero misrepresentation as deployable. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMBA_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_n2_m3_teachers.py --repo-root /home/hclau/quantum_chemistry_main --manifest-dir /home/hclau/swarm_runs/n2/m3_teachers/manifests --state-dir /home/hclau/swarm_runs/n2/m3_teachers/states --u-dir /home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices --output /home/hclau/swarm_runs/auditor/reports/n2_m3_independent_verify.json
```

## Auditor Notes

Non-blocking code note for @n2: scripts/n2_swarm/export_n2_teachers.py line 179 checks T.recorded.get("source_norm", 1.0) instead of np.linalg.norm(T.coefficients); our independent audit verified the actual raw vector norms directly on Z["x"] (all 1.000000000000 within 1e-15).
