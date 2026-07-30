# Frozen N2 controller evaluation audit

Status: **TRAINING_INTENTIONALLY_BLOCKED**

No controller was trained or selected by this harness.

## Frozen identities

- Dataset SHA-256: `b7e011f0ab81f2bec66bd88612f5a6551dad04f50cedaadc20a5d60b80494f3e`
- Protocol SHA-256: `1109a43058fff6690486f4480ed68d63f81a9edc3d45ef55d080fdfcfc0c28e2`
- Dataset records: 700
- Dataset-marked usable rows: 384

## Reference separation

- Primary exact/reduced-FCI rows: 378
- Secondary external-HCI rows (report-only): 6
- External-HCI MPS errors are not pooled into the primary error model.

## Leakage and split audit

- `schema_matches`: **PASS**
- `no_feature_leakage`: **PASS**
- `group_splits_disjoint`: **PASS**
- `reference_policy_resolved`: **PASS**
- `primary_split_coverage`: **PASS**
- `source_snapshots_verified`: **PASS**

Primary split groups:
- train: 354 rows, 23 indivisible groups
- validation: 12 rows, 3 indivisible groups
- test: 12 rows, 3 indivisible groups

## Training gate

- `helios_ideal_completed`: **PASS**
- `helios_noisy_completed`: **PASS**
- `helios_noisy_replication_or_shot_curve`: **FAIL**
- `three_geometry_outcomes_loaded`: **PASS**
- `minimum_usable_rows`: **PASS**

Blocking reasons:
- dataset gate false: helios_noisy_replication_or_shot_curve

## Prospective rule

After every gate passes, a separate trainer may fit train groups, use validation once to choose one predeclared configuration, open the R=1.5 test once, and then run a no-retuning transfer test on a genuinely new geometry or independent emulator stream.
