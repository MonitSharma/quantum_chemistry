# Generated N₂ summary

<!-- GENERATED:SYSTEM_SUMMARY:BEGIN -->
| Field | Value |
|---|---|
| Hamiltonian | `n2_ccpvdz_geometry_family` |
| Best project energy (Eh) | -108.961482845823 |
| Classical reference (Eh) | -108.961496200000 |
| Δ ref (mHa) | 0.013354 |
| Method | DMRG M2500 at 3.00A; audited interrupted retained state |
| Scientific label | `VALIDATED` |
| Variational | True |
| Converged | False |
| Current state | `M2500_anchors_replayed_3p00_stage_interrupted` |
| Current blocker | Both anchor states are independently evaluated. 0.90A passes its fixed-M solver gate but lacks bond-dimension convergence. 3.00A stopped after 21/24 sweeps at the 18-hour guard; its saved BEST state is validated, but the M2500 stage is incomplete. Neither state is an exact-ground-state certificate; seven other geometries retain historical replay mismatches. |
| Next experiment | Continue a byte-verified copy of the audited 3.00A BEST state with a small bounded zero-noise M2500 run, saving per-sweep retained energies and an independent final replay. Measure actual sweep scaling before larger M; test bond-dimension convergence and repair remaining geometry replay mismatches before curve-wide claims. |

| Promotion scope | Scientific label | Packaging status | Artifacts |
|---|---|---|---:|
| promoted | `EXPLORATORY` | `PROMOTED` | 1 |

<!-- GENERATED:SYSTEM_SUMMARY:END -->
