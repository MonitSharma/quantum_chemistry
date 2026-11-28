# Audit Certificate: `4fe4s` — `m2c_coo_pt2`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe4s4`
- **Claim Lane:** `classical_reference` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-28T01:00:27.005019+00:00` by `auditor`
- **Claim Summary:** [4Fe-4S] CAS(54e,36o) [72q] Milestone 2c: Broken-symmetry COO vs P2b split-NO vs ER-localized PT2 selected-CI ladder through K=3200 (d=10.24M), 12/12 retained checkpoints independently fresh-replayed on SMU with SmallUHF cross-check (honestly disclosed BS-UHF <S^2> ~ 8.76-9.00, NOT claimed singlet).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `states_replayed_on_smu` | `12 / 12` |
| `coo_K3200_d10p24M_energy_eh` | `-327.12523908888534` |
| `coo_K3200_s2_disclosed` | `8.839` |
| `max_abs_delta_eh` | `2.27e-13` |
| `max_residual_eh` | `4.63e-08` |
| `small_uhf_crosscheck_de` | `1.71e-13` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned LF 4Fe-4S FCIDUMP 4ef1d575... verified exact; COO orthogonal basis coo_basis.npz verified ||U^T U - I||_max=4.00e-15 and full tensor rotation equivalence against fcidump_4fe4s_coo.txt (max|dh1|=5.33e-15, max|dERI|=2.78e-16, dECORE=0.0); ER and P2b bases verified orthonormal < 1e-12. |
| `gate_2` | State Retention | Yes | **PASS** | All 12/12 state checkpoints (3 bases x K=512, 1024, 2048, 3200) plus coo_basis.npz and fcidump_4fe4s_coo.txt retained on SMU (/home/hclau/swarm_runs/fe4s4/coo_pt2_v1/) with SHA-256 recorded. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 12/12 states independently fresh-replayed on SMU NUMA 3 (8t, 143.98s): max|Delta E|=2.27e-13 Eh (< 1e-8), all norms=1.0; independent SmallUHF matvec cross-check on state_coo_matched_K512.npz passes with dE=1.71e-13 Eh. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | All 12/12 states verified strictly in (27a, 27b, M_S=0) with zero duplicate determinants; broken-symmetry spin contamination <S^2> = 8.7555-8.9961 independently verified exact (delta_S2=0.0) and honestly disclosed (never claimed as singlet). |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | All 12/12 states pass projected residual gate (max=4.63e-08 Eh < 1e-7 Eh); coo_matched K=3200 (d=10.24M) reaches -327.1252390889 Eh (-8.87 mEh vs P2b, -374.03 mEh vs ER). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions, 0 HQC, 0 shots; full classical wall time & RSS recorded in MILESTONE2C report and verified. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Matched K=512..3200 (d=262k..10.24M) across all 3 orbital bases with equal PT2 expansion and honest disclosure of unprojected BS-UHF spin contamination. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_fe4s4_m2c_coo.py --repo-root /home/hclau/quantum_chemistry_main --fe4s4-scripts /home/hclau/swarm_runs/auditor_replays/scripts --coo-dir /home/hclau/swarm_runs/fe4s4/coo_pt2_v1 --loc-basis /home/hclau/quantum_chemistry_main/research/4fe4s/prerun/results/localized_basis.npz --p2b-basis /home/hclau/quantum_chemistry_main/results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz --output /home/hclau/swarm_runs/auditor_replays/reports/fe4s4_m2c_coo_independent_verify.json
```

## Auditor Notes

Upgrades local-audit-clean M2c (#53) to full-claim PASS after independent SMU replay of all 12/12 checkpoints through d=10.24M.
