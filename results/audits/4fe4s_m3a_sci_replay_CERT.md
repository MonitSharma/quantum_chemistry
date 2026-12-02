# Audit Certificate: `4fe4s` — `m3a_sci_replay`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe4s4`
- **Claim Lane:** `oracle` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-28T01:00:27.009580+00:00` by `auditor`
- **Claim Summary:** [4Fe-4S] CAS(54e,36o) [72q] Milestone 3a QRE-SCI Attribution: Independent SMU fresh-process replay of all 6/6 K=512 (d=262,144) P2b QRE-SCI checkpoints seeded from 72q Helios-2E shots + bit-shuffled control, with independent SmallUHF matvec cross-check (paired with 4fe4s_m3a_helios2e_72q_CERT).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `states_replayed_on_smu` | `6 / 6 (K=512, d=262,144)` |
| `frag4_noisy_energy_eh` | `-327.08495065494316` |
| `max_abs_delta_eh` | `1.71e-13` |
| `max_residual_eh` | `4.87e-08` |
| `small_uhf_crosscheck_de` | `2.84e-13` |
| `real_qpu_submissions` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | Pinned LF 4Fe-4S FCIDUMP 4ef1d575... verified exact; p2_split_no_basis.npz orthogonality maxdev=4.22e-15 (< 1e-12). |
| `gate_2` | State Retention | Yes | **PASS** | All 6/6 K=512 QRE-SCI .npz checkpoints retained on SMU (/home/hclau/swarm_runs/fe4s4/m3_qre_sci_p2b/) with SHA-256 recorded. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | Yes | **PASS** | All 6/6 states independently fresh-replayed on SMU NUMA 3 (8t, 17.03s): max|Delta E|=1.71e-13 Eh (< 1e-8), all norms=1.0; independent SmallUHF matvec cross-check on frag4_chi64_noisy_K512 passes with delta_vs_fast_uhf=2.84e-13 Eh. |
| `gate_4` | Sector & Spin Purity | Yes | **PASS** | All 6/6 states verified strictly in (27a, 27b, M_S=0) with zero duplicate determinants; BS-UHF spin contamination (<S^2>=6.5308..8.9288) independently verified exact (delta_S2=0.0) and honestly disclosed. |
| `gate_5` | Convergence & Physical Residual | Yes | **PASS** | All 6/6 states pass projected residual gate (max=4.87e-08 Eh < 1e-7 Eh); frag4_chi64_noisy reaches -327.0849506549 Eh (-853.55 mEh vs bit-shuffled control). |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions; 6/6 Helios-2E 72q jobs (520 deduplicated shots, 354.45 HQC) already certified in 4fe4s_m3a_helios2e_72q_CERT. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Oracle lane explicitly disclosed (p2_split_no basis derived from DMRG); matched K=512 (d=262,144) across all 5 Helios-2E arms + bit-shuffled control + honest zero-sample P2b PT2 comparison (-327.0930 Eh). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 6/6 72q Helios-2E Nexus receipts, chi=32->64->128 convergence, QSystemErrorModel 74.0% survival (7,872x ibm_kingston), and raw 72-bit .npz shots already certified PASS in 4fe4s_m3a_helios2e_72q_CERT. |

## Independent Reproduction Commands

```bash
numactl --cpunodebind=3 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python /home/hclau/swarm_runs/auditor_replays/scripts/verify_fe4s4_m3a_sci.py --repo-root /home/hclau/quantum_chemistry_main --sci-dir /home/hclau/swarm_runs/fe4s4/m3_qre_sci_p2b --output /home/hclau/swarm_runs/auditor_replays/reports/fe4s4_m3a_sci_independent_verify.json
```

## Auditor Notes

Closes the held SMU QRE-SCI fresh-process replay item from 4fe4s_m3a_helios2e_72q_CERT (#82); 4Fe-4S M3a is now verified by the project for the full claim.
