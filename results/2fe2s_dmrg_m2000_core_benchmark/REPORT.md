# M=2000 CPU scaling results

| Cores | NUMA | mean DMRG s/sweep | mean end-to-end s/sweep | peak RSS GiB |
|---:|:---|---:|---:|---:|
| 18 | 0 | 416.09 | 484.99 | 48.09 |
| 36 | 0,1 | 261.18 | 302.80 | 49.25 |

36-core speedup versus 18 cores: **37.2%**.
Recommendation for eventual M=2000 production: **36 cores**. Measured speedup 37.2% versus doubling physical cores; use a 30% wall-time threshold for this short benchmark.

Numerical comparisons (absolute differences between corresponding runs):
- sweep1_ritz_abs_difference_eh: 1.162e-09 Eh
- sweep2_ritz_abs_difference_eh: 1.846e-09 Eh
- sweep1_direct_abs_difference_eh: 1.162e-09 Eh
- sweep2_direct_abs_difference_eh: 1.847e-09 Eh

Two-sweep timing benchmark only; not an M=2000 production or convergence run.

Execution note: the 18-core DMRG worker completed and flushed both sweeps, but a post-run JSON serialization error caused the wrapper exit code to be 1. Peak RSS was recovered from the completed `/usr/bin/time` record, no sweep was rerun, and the serialization issue was fixed before the 36-core run (exit code 0).
