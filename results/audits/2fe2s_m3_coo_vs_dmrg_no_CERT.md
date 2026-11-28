# Audit Certificate: `2fe2s` — `m3_coo_vs_dmrg_no`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe2s2`
- **Claim Lane:** `deployable` | **Quantum Involved:** `False`
- **Issued (UTC):** `2026-11-27T08:55:57.700416+00:00` by `auditor`
- **Claim Summary:** Deployable Core-Optimized Orbitals (COO) vs DMRG M=500 NO basis provenance & compactness-selection study on [2Fe-2S] CAS(30e,20o) (4 stamped deployable COO bases verified; winner coo_from_dmrg_no selected for Milestone 4).

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `winner_basis` | `coo_from_dmrg_no` |
| `winner_basis_sha256` | `1a34019299ab15f11f7f184a459d6b0f6906a86818e6f8f3c967307a155bab6b` |
| `bases_verified_on_smu` | `4 / 4` |
| `max_orthogonality_err` | `2.55e-15` |
| `reported_D60k_coo_from_dmrg_no_eh` | `-116.57790281` |
| `reported_D60k_dmrg_no_M500_eh` | `-116.5683282` |
| `reported_D60k_gain_vs_dmrg_no_meh` | `9.575` |
| `real_qpu_submissions` | `0` |
| `emulator_hqc` | `0` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | Yes | **PASS** | All 4 persisted COO orbital-basis .npz files independently verified on SMU against pinned FCIDUMP bd6ef317... (exact SHA-256, basis_identity, max ||U^T U - I|| <= 2.55e-15, classical-provenance/1 deployable). |
| `gate_2` | State Retention | No | **N/A** | Orbital-basis selection study (scope=gate1-provenance): all 4 stamped COO orbital-basis .npz files retained and verified on SMU; intermediate D=2k..60k compactness CI vectors were not persisted as .npz (non-record basis-selection benchmark; M4 production states will undergo full-claim Gate 2-5 certification). |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | Deferred to Milestone 4 full-claim audit for persisted ground-state vectors in coo_from_dmrg_no; independent SMU 876-det CISD replay on coo_from_dmrg_no and dmrg_no_M500 confirmed physical <S^2> ~ 1e-18 and residual < 1e-9 Eh on rotated Hamiltonians. |
| `gate_4` | Sector & Spin Purity | No | **N/A** | Diagnostic compactness ladder reports exact singlet <S^2> <= 2.61e-16 across all 6 bases and D=2k..60k in m3_coo_vs_dmrg_no.json. |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | Diagnostic compactness ladder reports physical projected residual <= 9.75e-09 Eh (< 1e-7 Eh) and COO FD gradient checks 2.87e-7 to 4.89e-7 across all 6 bases. |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | Complete classical resource ledger recorded (Stage 1: 1156.3s, Stage 2: 1254.8s, Stage 3: 1211.7s, 4t NUMA 3, 0.69 GiB peak RSS; upstream DMRG M=500 NO prep: 210.62s); ZERO real QPU submissions, 0 provider calls, 0 HQC. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | No | **PASS** | Pure deployable lane (oracle_used=false on all 4 stamped COO bases; upstream DMRG M=500 NO is Hamiltonian-only); matched spin-complete dimensions (D=2k, 10k, 30k, 60k) across all 6 bases; MILESTONE3_COO_VS_DMRG_NO.md verified digit-for-digit against m3_coo_vs_dmrg_no.json. |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | No | **N/A** | Not applicable (non-quantum milestone) |

## Independent Reproduction Commands

```bash
python results/audits/verify_fe2s2_m1_m3.py --m1-dir /home/hclau/swarm_runs/fe2s2/m1_dmrg_transition --m3-dir /home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no --m3-json /home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/m3_coo_vs_dmrg_no.json
```

## Auditor Notes

Scope is gate1-provenance (deployable orbital-basis certification & compactness selection for M4, not a standalone ground-state energy record claim). All 4 COO basis .npz artifacts independently verified PASS on SMU (SHA-256, basis_identity, orthogonality <= 2.55e-15, classical-provenance/1 deployable). Non-blocking provenance note: coo_from_dmrg_no and coo_from_dmrg_no_nat set parent_basis_sha256=null inside provenance_json while m3_coo_vs_dmrg_no.json pins dmrg_no_sha256=6d7e8694... at top level; recommend stamping parent_basis_sha256 inside provenance_json on future derived bases. Intermediate D=2k..60k CI states were not persisted as .npz; Milestone 4 ground-state claims in coo_from_dmrg_no will undergo full-claim Gate 1-8 certification.
