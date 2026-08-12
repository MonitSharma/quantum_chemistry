# Phase-B-R Pilot Audit

## Finding

The machine-readable historical records are internally consistent. The
apparent discrepancy is a documentation error, not a raw-data or solver
serialization error.

The affected replicate is `H2_v3_confirm_01`, sourced from
`results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_01/`.
Its primary seed contains exactly four explicit joint determinants. The
restart records report three survivors and one non-survivor:

```text
seed_joint_count       = 4
seed_survival_count    = 3
seed_survival_fraction = 0.75
non-survivor            = (360435, 621559)
```

The same values occur in the historical solver summary and survival table.
The raw v3 analysis and seed manifest both reproduce the four-determinant
seed, so no determinant was silently duplicated or lost while writing the
records. The discrepancy arose because the closeout prose generalized from
the other physical records and stated that all tracked physical determinants
survived.

## Preservation and correction

Historical raw results were not modified. The current B-R closeout prose was
corrected prospectively to state the four-determinant support and the `3/4`
survival result. Phase B.2 uses explicit joint determinant cardinalities and
does not infer a fixed five-determinant seed when a physical job supplies
fewer than five eligible determinants.

## Evidence

- `results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_01/analysis.json`
- `results/qat_phase_b_restart_2fe2s/seeds/seed_manifest.json`
- `results/qat_phase_b_restart_2fe2s/solver/solver_summary.json`
- `results/qat_phase_b_restart_2fe2s/survival/seed_survival.json`
- `results/qat_phase_b_restart_2fe2s/reports/table_discovery_trajectories.csv`
