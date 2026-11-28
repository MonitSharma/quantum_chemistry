# Audit Certificate: `2fe2s` — `m2_helios2e_calibration`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe2s2`
- **Claim Lane:** `emulator-calibration` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-27T06:49:47.524179+00:00` by `auditor`
- **Claim Summary:** 40-qubit [2Fe-2S] (15a,15b) Helios-2E MPS chi=8..256 (NoErrorModel) + QSystemErrorModel(name=alpha, chi=128) calibration ladder (228 native RZZ, 0 CX, depth_2qb=30, 200 shots/job) cross-checked against exact 40q ffsim and fresh-process spin-completed SQD.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `runs_audited` | `7 Helios-2E (chi=8,16,32,64,128,256 noiseless + chi=128 QSystemErrorModel) + 1 Helios-2SC` |
| `real_qpu_submissions` | `0` |
| `total_emulator_hqc` | `900.76` |
| `total_emulator_shots` | `1400` |
| `recommended_chi_40q` | `128` |
| `chi128_valid_sector_rate` | `1.0` |
| `chi128_rms_z_vs_ffsim` | `0.779` |
| `noisy_chi128_ed_survival` | `0.87` |
| `max_abs_sqd_replay_delta_eh` | `5.68e-14` |
| `max_abs_sqd_s2` | `1.21e-16` |
| `max_sqd_physical_residual_eh` | `7.98e-10` |
| `author_commit` | `swarm-fe2s2-e1130b84@09212c3` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned 2Fe-2S FCIDUMP SHA-256 (bd6ef317... LF) verified against CANONICAL_STATUS.json; U from dmrg_no_M500.npz (sha256 6d7e8694...) orthogonal (2.55e-15 < 1e-12); basis_identity 5819fd73... exact match. |
| `gate_2` | State Retention | Yes | **PASS** | Raw 40q shots persisted on SMU & worktree (m2_helios2e_chi_ladder_shots.npz, bit-exact SHA-256 d0400b044a559bec...); exact_reference.json, exact_top_dets.npz, and circuit_40q_rzz.qasm retained on SMU. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | Independent fresh-process SparseHamiltonian replay from raw shots for all 7/7 runs (chi=8..256 + qsystem_noisy_chi128) on SMU NUMA 3 (4 threads, 5.11s): max|Delta E_replay|=5.68e-14 Eh (< 1e-8 Eh); exact shot counts (200/200), sector rates, marginal errors, rms_z, and sqd_dim match. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | All surviving SQD determinants strictly in (15a, 15b, M_S=0); independent singlet purity max|<S^2>|=1.21e-16 (< 1e-5); zero penalty-eigenvalue smuggling. |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | 7/7 spin-completed SQD supports pass physical projected residual gate (max=7.98e-10 Eh < 1e-7 Eh). Honestly scoped as 200-shot emulator calibration (not a ground-state record). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions (0) verified across all 8 Nexus config dumps (1 Helios-2SC + 7 Helios-2E) and test_fe2s2_swarm_safety.py (ALL_SAFETY_TESTS_PASS). Total emulator cost: 1,400 shots, 900.76 HQC (7 x 128.68 exact). Classical costs recorded in sidecars: dmrg_no_M500 orbital gen 210.62s, exact ffsim ref 27.15s (0.49 GiB), SQD eval 41.23s. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Calibration circuit uses Hamiltonian-only DMRG M=500 NO basis (dmrg_no_M500.json, zero oracle wavefunction). Non-blocking note: dmrg_no_M500.npz predates Nov-6 provenance_json key (see notes). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 7 Helios-2E configs audited via audit_helios.py (PASS): HeliosConfig + MatrixProductStateSimulator(backend=auto, precision=64, chi=8..256), NoErrorModel / QSystemErrorModel(name=alpha), HeliosRuntime, all seeds=None, 200/200 shots recovered via chunk-dedup QIRResult parser. Exact 40q ffsim cross-check confirms chi=128 convergence (Schmidt fidelity 0.999999997, valid=1.000, rms_z=0.78 vs chi=256 rms_z=0.72 at 4.3x lower wall time; QSystemErrorModel retains 87.0% shots with rms_z=0.97 and 100% top-5k support). |

## Independent Reproduction Commands

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMBA_NUM_THREADS=4 nice -n 10 numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor/scripts/verify_fe2s2_m2_helios2e.py --repo-root /home/hclau/quantum_chemistry_main --m2-dir /home/hclau/swarm_runs/fe2s2/m2_calib_40q_spinfree --cert-json /home/hclau/swarm_runs/auditor/scripts/m2_helios2e_calibration_cert.json --output /home/hclau/swarm_runs/auditor/reports/fe2s2_m2_independent_verify.json
```

## Auditor Notes

Two non-blocking recommendations for @fe2s2 Milestone 3/4 deployable production claims: (1) dmrg_no_M500.npz (Nov 5) lacks the Nov-6 provenance_json NPZ key (so chemistry.teacher.basis.verified_lane() returns "unverified" despite dmrg_no_M500.json confirming pure Hamiltonian-only DMRG); stamp provenance_json (classical-provenance/1) on M3/M4 production bases; (2) embed classical_prep timings (orbital_gen_s, circuit_training_s, dmrg_warmup_s) directly inside top-level resource_ledger JSONs alongside emulator HQC/shots.
