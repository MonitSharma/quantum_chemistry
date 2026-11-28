# Audit Certificate: `4fe4s` — `m3a_helios2e_72q`

- **Verdict:** **PASS**
- **Scientific Label:** `VALIDATED` (requested: `VALIDATED`)
- **Author:** `@fe4s4`
- **Claim Lane:** `oracle` | **Quantum Involved:** `True`
- **Issued (UTC):** `2026-11-27T11:11:12.966360+00:00` by `auditor`
- **Claim Summary:** [4Fe-4S] Milestone 3a: 72-qubit Quantinuum Helios-2E 6/6 emulation suite (520 shots, 354.45 HQC, 0 QPU), chi=32->64->128 convergence & QSystemErrorModel 74% sector survival audit, and matched K=512 QRE-SCI attribution.

## Verified Headline Metrics

| Metric | Value |
|---|---|
| `real_qpu_submissions` | `0` |
| `n_helios2e_jobs` | `6` |
| `total_helios2e_shots` | `520 / 520` |
| `total_helios2e_hqc` | `354.45` |
| `raw_72q_npz_independently_verified` | `6 / 6` |
| `frag4_chi64_vs_128_occ_tot_mae` | `0.0417` |
| `frag4_chi64_vs_128_sz_mae` | `0.0447` |
| `frag4_chi64_noisy_joint_survival` | `74.0% (7,872x ibm_kingston)` |
| `frag4_noisy_vs_shuffled_K512_meh` | `-853.55 mEh` |
| `frag4_noisy_inferred_pairing` | `12_34 (+8.534)` |

## Gate Summary

| Gate | Requirement | Required | Status | Summary |
|---|---|---|---|---|
| `gate_1` | Hamiltonian & Orbital Provenance | No | **PASS** | Pinned live QAT [4Fe-4S] FCIDUMP 4ef1d575... and P2b split-localized natural orbitals (orth=4.22e-15, already Gate-1 verified in 4fe4s_m1_bs_sqd_attribution_CERT) match across M3a receipts. |
| `gate_2` | State Retention | No | **N/A** | Scope=helios-calibration: all 6 raw 72-bit Helios-2E shot .npz files retained locally & SHA-256 hashed; 6 retained K=512 QRE-SCI state .npz files on SMU queued for independent SMU replay once SSH approval is granted. |
| `gate_3` | Independent Fresh-Process Rayleigh Replay | No | **N/A** | All 6/6 raw 72-bit shot .npz arrays independently decoded & recomputed locally (100% match on joint (27,27) survival, unique alpha/beta, occ_a/b, frag_sz_sz_corr, occ_tot_MAE, sz_MAE, pairing scores). Independent SMU Rayleigh replay of the 6 K=512 QRE-SCI .npz states (worker qre_sci_replay.json 6/6 PASS max|dE|=1.71e-13 Eh) queued with #53 SSH-approval backlog. |
| `gate_4` | Sector & Spin Purity | No | **N/A** | Exact (27,27) sector conservation independently verified on all 520 raw shots (100% ideal frag4/lucj, 74% noisy frag4, 76% ideal long-range qre); broken-symmetry QRE-SCI <S^2>=6.53-8.93 honestly disclosed (not claimed singlet). |
| `gate_5` | Convergence & Physical Residual | No | **N/A** | Worker QRE-SCI replay reports physical residual <= 4.87e-08 Eh (< 1e-7 Eh) across all 6 K=512 states. |
| `gate_6` | Full Resource Ledger & Zero-QPU Compliance | Yes | **PASS** | ZERO real QPU submissions enforced via allowlist unit tests (test_fe4s4_swarm_helios_circuits.py PASS) and audited across Helios-2SC + 6 Helios-2E jobs; exact 354.45 HQC across 520/520 deduplicated shots; P2b oracle orbital-prep separated cleanly in ledger. |
| `gate_7` | Oracle vs Deployable Separation & Matched Controls | Yes | **PASS** | Honest lane=oracle orbital-prep disclosure (P2b split-NO from DMRG 1-RDM); matched K=512 (d=262k) QRE-SCI attribution against bit-shuffled null (+853.6 mEh gain) and 1-layer LUCJ (+43-53 mEh raw, +7.9 mEh at K=512), while honestly disclosing that unprojected SCI trails zero-sample P2b PT2 by 8 mEh and stays spin-contaminated (<S^2>=8.79). |
| `gate_8` | Helios-2E MPS Audit & Exact Cross-Check | Yes | **PASS** | All 6/6 72q Helios-2E MPS jobs verified (HeliosConfig + MatrixProductStateSimulator precision=64 + NoErrorModel / QSystemErrorModel(alpha)); chi=32->64->128 convergence independently recomputed from raw .npz shots (chi=64 vs 128 occ_tot_MAE=0.0417, sz_MAE=0.0447; noisy 74% survival = 7,872x ibm_kingston, pairing 12_34 +8.53); 520/520 multi-chunk deduplicated shots verified. |

## Independent Reproduction Commands

```bash
python results/audits/verify_fe4s4_m3a_helios2e.py --worktree <swarm-fe4s4-worktree> --output results/audits/fe4s4_m3a_independent_verify.json
```

## Auditor Notes

Scope is helios-calibration (Gates 6, 7, 8 PASS; all 6 raw 72-bit Helios-2E .npz shot files independently decoded and verified locally with 4-decimal match on occ_tot_MAE, sz_MAE, joint (27,27) survival, and inter-Fe pairing scores; test_fe4s4_swarm_helios_circuits.py PASS). SMU independent fresh-process Rayleigh replay of the 6 retained K=512 QRE-SCI .npz states (worker qre_sci_replay.json 6/6 PASS, max|dE|=1.71e-13 Eh) is queued alongside #53 pending user SSH approval to smu_server. Two minor non-blocking provenance/editorial notes: (1) frag4_chi32_ideal (20-shot smoke job f86c8101..., 18.03 HQC) omits an inline backend_config dict in submitted_jobs.json (the 5 production 100-shot jobs and Helios-2SC receipt all include full HeliosConfig dumps); (2) Line 38 of MILESTONE3_HELIOS2E_SQDMRG_REPORT.md quotes frag_mean_elec [14.01, 13.16, 13.00, 13.83] (which are frag4_chi64_ideal values) after referencing ideal chi=128 ([13.93, 13.06, 13.11, 13.90]) — recommend clarifying chi=64 vs chi=128 in text.
