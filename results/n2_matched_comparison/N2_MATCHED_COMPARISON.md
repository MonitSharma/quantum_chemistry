# N2 matched Hamiltonian and solver-space comparison

All rows use the frozen CAS(8e,8o) Hamiltonian and exact active-space FCI reference. Classical comparators are allocated the exact (unique alpha, unique beta) solver shape of each quantum view.

| Matched view | Proposal | Shape | Error (mHa) | Valid % | Joint support |
|---|---|---:|---:|---:|---:|
| ideal_500/100-shot/postselected | ideal-Helios-1E | 14x13 | 53.949 | 100.0 | 42 |
| ideal_500/100-shot/postselected | diagonal-CI | 14x13 | 204.825 | n/a | n/a |
| ideal_500/100-shot/postselected | FCI-oracle | 14x13 | 62.699 | n/a | n/a |
| ideal_500/100-shot/postselected | random-valid (mean +/- sd) | 14x13 | 452.257 +/- 132.401 | n/a | n/a |
| ideal_500/100-shot/postselected | HF-connected-random (mean +/- sd) | 14x13 | 421.144 +/- 52.088 | n/a | n/a |
| ideal_500/100-shot/recovered | ideal-Helios-1E-plus-S-CORE | 14x13 | 53.949 | 100.0 | 42 |
| ideal_500/100-shot/recovered | diagonal-CI | 14x13 | 204.825 | n/a | n/a |
| ideal_500/100-shot/recovered | FCI-oracle | 14x13 | 62.699 | n/a | n/a |
| ideal_500/100-shot/recovered | random-valid (mean +/- sd) | 14x13 | 452.257 +/- 132.401 | n/a | n/a |
| ideal_500/100-shot/recovered | HF-connected-random (mean +/- sd) | 14x13 | 421.144 +/- 52.088 | n/a | n/a |
| ideal_500/500-shot/postselected | ideal-Helios-1E | 18x19 | 53.815 | 100.0 | 79 |
| ideal_500/500-shot/postselected | diagonal-CI | 18x19 | 91.633 | n/a | n/a |
| ideal_500/500-shot/postselected | FCI-oracle | 18x19 | 20.720 | n/a | n/a |
| ideal_500/500-shot/postselected | random-valid (mean +/- sd) | 18x19 | 411.219 +/- 94.636 | n/a | n/a |
| ideal_500/500-shot/postselected | HF-connected-random (mean +/- sd) | 18x19 | 388.352 +/- 81.577 | n/a | n/a |
| ideal_500/500-shot/recovered | ideal-Helios-1E-plus-S-CORE | 18x19 | 53.815 | 100.0 | 79 |
| ideal_500/500-shot/recovered | diagonal-CI | 18x19 | 91.633 | n/a | n/a |
| ideal_500/500-shot/recovered | FCI-oracle | 18x19 | 20.720 | n/a | n/a |
| ideal_500/500-shot/recovered | random-valid (mean +/- sd) | 18x19 | 411.219 +/- 94.636 | n/a | n/a |
| ideal_500/500-shot/recovered | HF-connected-random (mean +/- sd) | 18x19 | 388.352 +/- 81.577 | n/a | n/a |
| noisy_500/100-shot/postselected | noisy-Helios-1E | 17x14 | 123.600 | 51.0 | 37 |
| noisy_500/100-shot/postselected | diagonal-CI | 17x14 | 94.914 | n/a | n/a |
| noisy_500/100-shot/postselected | FCI-oracle | 17x14 | 59.759 | n/a | n/a |
| noisy_500/100-shot/postselected | random-valid (mean +/- sd) | 17x14 | 438.986 +/- 112.019 | n/a | n/a |
| noisy_500/100-shot/postselected | HF-connected-random (mean +/- sd) | 17x14 | 397.772 +/- 84.506 | n/a | n/a |
| noisy_500/100-shot/recovered | noisy-Helios-1E-plus-S-CORE | 29x27 | 43.845 | 51.0 | 75 |
| noisy_500/100-shot/recovered | diagonal-CI | 29x27 | 2.561 | n/a | n/a |
| noisy_500/100-shot/recovered | FCI-oracle | 29x27 | 1.903 | n/a | n/a |
| noisy_500/100-shot/recovered | random-valid (mean +/- sd) | 29x27 | 349.508 +/- 98.334 | n/a | n/a |
| noisy_500/100-shot/recovered | HF-connected-random (mean +/- sd) | 29x27 | 321.333 +/- 107.271 | n/a | n/a |
| noisy_500/500-shot/postselected | noisy-Helios-1E | 30x31 | 48.126 | 55.2 | 113 |
| noisy_500/500-shot/postselected | diagonal-CI | 30x31 | 2.495 | n/a | n/a |
| noisy_500/500-shot/postselected | FCI-oracle | 30x31 | 1.708 | n/a | n/a |
| noisy_500/500-shot/postselected | random-valid (mean +/- sd) | 30x31 | 317.327 +/- 91.706 | n/a | n/a |
| noisy_500/500-shot/postselected | HF-connected-random (mean +/- sd) | 30x31 | 239.991 +/- 62.610 | n/a | n/a |
| noisy_500/500-shot/recovered | noisy-Helios-1E-plus-S-CORE | 50x50 | 9.348 | 55.2 | 233 |
| noisy_500/500-shot/recovered | diagonal-CI | 50x50 | 0.954 | n/a | n/a |
| noisy_500/500-shot/recovered | FCI-oracle | 50x50 | 0.810 | n/a | n/a |
| noisy_500/500-shot/recovered | random-valid (mean +/- sd) | 50x50 | 208.690 +/- 49.216 | n/a | n/a |
| noisy_500/500-shot/recovered | HF-connected-random (mean +/- sd) | 50x50 | 209.893 +/- 45.718 | n/a | n/a |

The FCI-oracle is a non-deployable privileged diagnostic, not a guaranteed optimal fixed-product subspace. Replicate-to-replicate energy variance is intentionally null: one execution per mode cannot estimate it. The independent replication/shot curve is the remaining paid validation gate.

