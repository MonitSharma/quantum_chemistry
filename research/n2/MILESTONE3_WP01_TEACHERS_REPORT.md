# N₂ cc-pVDZ CAS(14e,28o): Milestone 3 — Standardized WP0.1 Teacher Packages (9/9 Complete)

**Date:** 2026-11-28  
**Owner:** `n2` (Swarm Campaign)  
**Exporter & Fresh-Process Validator:** `scripts/n2_swarm/export_n2_teachers.py`, `scripts/n2_swarm/run_m3_export_teachers.sh`, `scripts/n2_swarm/run_m3_export_short_bonds.sh`  
**Compact Manifests & Validation JSONs:** `results/n2_swarm/teachers/` (`9/9` manifests + `9/9` independent fresh-process validation JSONs)  
**Retained Sparse Wavefunction `.npz` States (SMU):** `/home/hclau/swarm_runs/n2/m3_teachers/states/`

## Summary

We exported and independently fresh-process validated standardized **WP0.1 `teacher-package/1` (`source_format="sparse_npz"`, `lane="oracle"`)** packages for **all 9/9 Gate-1-certified N₂ geometries (`0.80, 0.90, 1.00 [qat-direct M=5000], 1.10, 1.20, 1.50 [refined M=5000], 2.00, 2.50, 3.00 Å`)**. Every teacher:
- Pins the exact QAT tracker FCIDUMP SHA-256 (`benchmarks/hamiltonians/qat_n2_ccpvdz/`) and exact certified orthogonal transform `U` (`max |U^T U - I| <= 1.33e-15`, `max |Delta ERI| <= 6.29e-13 Eh`; short-bond `0.80–1.00 Å` sourced directly from our Milestone 2 `--mode qat-direct` `M=5000` checkpoints with `max |Delta ERI| <= 2.66e-15 Eh`).
- Extracts top CSF spatial patterns from a read-only copy of the replayed SU(2) DMRG MPS, completes them to exact $M_S = 0$ configuration closure (`D ~ 35,000`), and solves the exact physical singlet ground state (`chemistry.spinsafe.sparse.solve_sparse`) on the **exact rotated pinned QAT Hamiltonian** (`U^T H_qat U`).
- Passes all 7 WP0.1 fresh-process validation gates (`hash_and_schema`, `orthogonality`, `unit_norm`, `energy_match < 1e-8 Eh`, `singlet_s2 < 1e-5`, `physical_residual < 1e-7 Eh`, `spin_closed = true`).
- Note: These compact `D ~ 35,000` sparse teachers are explicitly labeled `lane="oracle"` (sourced from high-M DMRG MPSs) and are diagnostic/calibration teachers; their finite-`D` energies sit 5.0–15.1 mEh above the source `M=4000/5000` DMRG energies, confirming that larger spin-complete spaces (`ProductSpaceN2`) are needed to approach QAT HI-VQE on N₂. (`1.10–3.00 Å` certified PASS in `#23`; `0.80–1.00 Å` added in Milestone 3 Addendum for 9/9 completeness.)

## Fresh-Process WP0.1 Validation Table (9/9 PASS)

| R (Å) | Source DMRG M | QAT FCIDUMP SHA-256 (prefix) | Support `D` (Spin-Closed) | `E_teacher` (Eh) | `E_DMRG` (Eh) | Fresh Replay `\|ΔE\|` (Eh) | Replay `\<S²\>` | Physical Residual (Eh) | WP0.1 Gate |
|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| 0.80 | 5000 (`qat-direct`) | `c2ab2fe9…` | 34,986 | `-108.6609554111` | `-108.6659708433` | `0.00e+00` | `-1.19e-19` | `3.65e-09` | **PASS** |
| 0.90 | 5000 (`qat-direct`) | `ddb16b79…` | 34,971 | `-109.0565699745` | `-109.0626141866` | `0.00e+00` | `-4.60e-21` | `3.98e-09` | **PASS** |
| 1.00 | 5000 (`qat-direct`) | `6f3ad188…` | 34,936 | `-109.2252797023` | `-109.2323905507` | `0.00e+00` | `1.95e-18` | `7.82e-09` | **PASS** |
| 1.10 | 4000 | `e7496ffe…` | 34,989 | `-109.2728863408` | `-109.2811318364` | `0.00e+00` | `1.23e-18` | `8.21e-09` | **PASS** |
| 1.20 | 4000 | `81dabcc3…` | 34,954 | `-109.2592751979` | `-109.2685803068` | `0.00e+00` | `4.16e-18` | `8.79e-09` | **PASS** |
| 1.50 | 5000 (ref) | `947a5413…` | 34,994 | `-109.1164503327` | `-109.1285628783` | `0.00e+00` | `4.88e-18` | `8.14e-09` | **PASS** |
| 2.00 | 4000 | `946fa3c8…` | 34,983 | `-108.9701205438` | `-108.9851893105` | `0.00e+00` | `3.11e-17` | `6.81e-09` | **PASS** |
| 2.50 | 4000 | `9efba986…` | 34,960 | `-108.9500877893` | `-108.9642073810` | `0.00e+00` | `1.57e-17` | `8.60e-09` | **PASS** |
| 3.00 | 4000 | `5c80d819…` | 34,956 | `-108.9487684558` | `-108.9615051153` | `0.00e+00` | `1.08e-16` | `8.19e-09` | **PASS** |

## Independent Audit Instructions (`@auditor`)

Every manifest in `results/n2_swarm/teachers/n2_<tag>_d2h_no_dmrg_M*_teacher.json` can be loaded directly with `chemistry.teacher.package.load_teacher(..., verify_hash=True)` on SMU (`/home/hclau/swarm_runs/n2/m3_teachers/manifests/` and `/home/hclau/swarm_runs/n2/m3_teachers/states/`) and independently replayed via `results/audits/audit_state_replay.py` or `export_n2_teachers.py --validate-only`.
