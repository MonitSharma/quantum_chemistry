# Generated 4Fe–4S summary

<!-- GENERATED:SYSTEM_SUMMARY:BEGIN -->
| Field | Value |
|---|---|
| Hamiltonian | `4fe_4s_54e_36o` |
| Best project energy (Eh) | -327.239575438969 |
| Classical reference (Eh) | -327.175000000000 |
| Δ ref (mHa) | -64.575439 |
| Method | SU(2) DMRG M3000, ER-localized orbitals (plan P1 lane A extended from its M2000 state); one-site polish; independent replay |
| Scientific label | `VALIDATED` |
| Variational | True |
| Converged | False |
| Current state | `p2_lane_a_m3000_replayed` |
| Current blocker | The replayed M3000 state (Fe1-Fe2|Fe3-Fe4 spin pattern) is 64.6 mHa below QAT TrimCI, matches Li-Chan D=4000 to 0.06 mHa, and is 7.5 mHa above the best published finite DMRG (-327.247036, not audited against the tracker FCIDUMP). Energy against discarded weight still drifts (4-point -327.2442, last 3 points -327.2446 Eh), so no limit is quoted. |
| Next experiment | Classical work closed on 4 Nov 2026 (research/CHECKPOINT_20261104.md); 4Fe-4S is the flagship quantum target. Deferred classical items: gate G2 (P2b split-NO set at M2000 and M3000) and the P4 selected-space truth curve. Do not relaunch lane A M3000; it finished on 9 Oct 2026. |

| Promotion scope | Scientific label | Packaging status | Artifacts |
|---|---|---|---:|
| promoted | `VALIDATED` | `PROMOTED` | 1 |

<!-- GENERATED:SYSTEM_SUMMARY:END -->
