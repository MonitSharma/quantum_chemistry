# Audit Certificate: `2fe2s` — `m4_part_b2_hybrid_singlet`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe2s2`
- **Claim Lane:** `deployable` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-28T01:00:27.001168+00:00` by `auditor`
- **Claim Summary:** [2Fe-2S] CAS(30e,20o) [40q] Milestone 4 Part B2: 10,000,000-determinant deployable hybrid singlet (-116.6055823783 Eh, +26.74 uEh above exact FCI) in coo_from_dmrg_no seeded by real Quantinuum Helios-2E QSystemErrorModel chi=128 shots (86a76960), independently fresh-replayed on SMU.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `author_commit` | `swarm-fe2s2-e1130b84@ee8c337` |
| `dimension` | `10000000` |
| `independent_replay_energy_eh` | `-116.60558237831448` |
| `gap_to_exact_fci_ueh` | `26.74` |
| `delta_eh` | `-1.2789769243681803e-13` |
| `independent_s2` | `2.386462823008097e-17` |
| `physical_residual_eh` | `9.819213383774608e-09` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned canonical LF FCIDUMP bd6ef317... verified exact against CANONICAL_STATUS.json; coo_from_dmrg_no basis (1a340192..., M3 project-verified) matches vector U with max_err=0.0 and ||U^T U - I||_max=8.88e-16. |
| `gate_2` | State Retention | Yes | **PASS** | Persisted 10,000,000-det final vector fe2s2_hybrid_singlet.final.npz retained on SMU with exact SHA-256 80883adc... (371,818 spin-complete spatial patterns). |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | Independent pure-PySCF/NumPy fresh-process replay on SMU NUMA 3 (8t, 195.2s, zero worker solver imports): E=-116.60558237831448 Eh vs recorded -116.60558237831435 Eh, delta_eh=-1.28e-13 Eh (< 1e-8), raw_norm=1.000000000000. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | Exact (15a, 15b, M_S=0) sector verified via 1-RDM traces (15.000000, 15.000000); exact singlet purity <S^2>=2.39e-17 (< 1e-5); zero penalty-eigenvalue smuggling. |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | Support independently verified configuration-complete (spin_closed=True, 371,818 patterns); physical projected residual ||P_S(H-E)|psi>||_2 = 9.82e-09 Eh (< 1e-7 Eh); monotonic 60k->10M ladder (+26.74 uEh above FCI, E+PT2 +7.42 uEh). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions (tests/test_fe2s2_swarm_safety.py PASS); full resource ledger recorded: M4 1,100 Helios-2E shots / 633.42 HQC (full 2fe2s campaign 2,500 shots / 1,534.18 HQC; M2 86a76960 128.68 HQC reused at 0 extra HQC), classical basis prep 1,254.8s COO (+210.62s DMRG M=500 NO = 1,465.4s), solver 26,696.5s (12t, 21.30 GiB RSS), replay 217.5s. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | 100% deployable lane (oracle_used=False on coo_from_dmrg_no); honest 4-arm ablation (X_Q <= 0 vs matched 1-step Arm A at D=25k) and Table 4 variance disclosures intact; beats prior Arm A (-0.2107 mEh), HI-VQE (-0.8034 mEh, 6.39x fewer dets), BS-SQD (-1.6184 mEh, 21x fewer dets). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | Seed shots m2_helios2e_chi_ladder_shots.npz (SHA d0400b04..., qsystem_noisy_chi128 job 86a76960, 174/200=87.0% ED survival, 81 unique valid dets) already Gate-8 certified in 2fe2s_m2_helios2e_calibration_CERT; M4 8/8 suite & 40q zero-ancilla phase-interference certified in 2fe2s_m4_part_a_qre_helios2e_CERT & 2fe2s_m4_part_b1_phase_interference_CERT. |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_fe2s2_m4_part_b2.py --output /home/hclau/swarm_runs/auditor_replays/reports/fe2s2_m4_part_b2_independent_verify.json
```

## Auditor Notes

Completes 100% independent SMU Gate 1-8 certification of all 4 [2Fe-2S] milestones (M1-M4, 0 defects, 0 real QPU submissions). Ready for branch merge into main.
