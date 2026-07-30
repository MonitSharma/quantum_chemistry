# Cached N2 S-CORE recovery-policy study

Generated UTC: `2026-07-27T07:15:11.202326+00:00`

No new sampling was performed. Sampling seeds 1–2 were used for tuning, and seed 3 was held out for validation.

## Predeclared policy

- initialization: `hf`
- recovery iterations: `1`
- deterministic joint-determinant cap: `none`
- base recovery seed: `0` (iteration seed = base + iteration index)

This single policy applies to both sizes and all shot counts. The selected policy minimizes mean absolute energy error on the tuning split only.

## Held-out validation

| Size | Shots | Seed | Error (mHa) | Postselection (mHa) | Joint dets | Unique α/β | Cartesian α×β envelope |
|---|---:|---:|---:|---:|---:|---:|---:|
| 24q | 2000 | 3 | 12.415 | 25.745 | 759 | 122/106 | 12932 |
| 24q | 5000 | 3 | 8.778 | 18.243 | 1320 | 162/159 | 25758 |
| 28q | 2000 | 3 | 18.735 | 77.547 | 712 | 159/145 | 23055 |
| 28q | 5000 | 3 | 12.388 | 48.596 | 1332 | 227/215 | 48805 |
| 28q | 10000 | 3 | 9.683 | 26.758 | 2083 | 296/277 | 81992 |

The solver diagonalizes the listed joint determinants. The α×β value is the exact Cartesian envelope implied by the unique spin strings; it is reported for resource accounting and is not mislabeled as the solver's joint-subspace dimension.

## Frozen-policy statistics across all three seeds

| Size | Shots | Mean ± population SD (mHa) | Worst (mHa) | Seeds |
|---|---:|---:|---:|---|
| 24q | 2000 | 12.322 ± 0.870 | 13.338 | 1,2,3 |
| 24q | 5000 | 8.129 ± 0.719 | 8.778 | 1,2,3 |
| 28q | 2000 | 19.197 ± 0.672 | 20.147 | 1,2,3 |
| 28q | 5000 | 13.420 ± 1.024 | 14.815 | 1,2,3 |
| 28q | 10000 | 10.172 ± 0.369 | 10.575 | 1,2,3 |

## Split statistics

- tuning_selected_statistics: mean `12.772` mHa, standard deviation `3.975` mHa, worst `20.147` mHa over `10` observations
- validation_selected_statistics: mean `12.400` mHa, standard deviation `3.483` mHa, worst `18.735` mHa over `5` observations
