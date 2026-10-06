# M=1000 two-sweep cycle convergence audit

Raw adjacent-sweep status: **not_converged** (preserved unchanged).
Cycle convergence: **cycle_converged**; 2 trailing stable complete cycles (2 required), tolerance 1.0e-08 Eh.

The raw history is immutable; this audit uses same-parity endpoint changes and does not relabel even/odd as forward/backward.

| Cycle end sweep | Δ same parity (E[n] vs E[n−2]) Eh | Δ other parity Eh | Stable |
|---:|---:|---:|:---:|
| 26 | 2.655383e-09 | 2.123784e-09 | yes |
| 28 | 2.440018e-09 | 1.970506e-09 | yes |
| 30 | 2.217334e-09 | 1.666621e-09 | yes |
| 32 | 3.082903e-08 | 1.583885e-09 | no |
| 34 | 4.539658e-08 | 1.214119e-09 | no |
| 36 | 8.733196e-09 | 1.745065e-08 | no |
| 38 | 5.803940e-09 | 7.722406e-09 | yes |
| 40 | 5.054233e-09 | 5.670671e-09 | yes |

## Final adjacent changes

| To sweep | ΔE checkpoint Eh |
|---:|---:|
| 33 | -5.792199e-07 |
| 34 | +5.338233e-07 |
| 35 | -5.512740e-07 |
| 36 | +5.425408e-07 |
| 37 | -5.502632e-07 |
| 38 | +5.444592e-07 |
| 39 | -5.501299e-07 |
| 40 | +5.450757e-07 |

## Endpoint oscillation

Mean peak-to-peak gap across the last 10 adjacent endpoint pairs: 5.526825e-07 Eh.
Corresponding half-amplitude: 2.763412e-07 Eh.

## Energy and truncation record

- Final Block2 Ritz energy: -116.605151894774 Eh
- Best persisted MPS expectation: -116.605035775517 Eh (sweep 39)
- Final persisted MPS expectation: -116.605035230441 Eh
- Best MPS minus certified full-CAS reference: 0.000573215711 Eh (0.573216 mEh)
- Final discarded weight: 7.622179e-05

This audit classifies the M=1000 trajectory only; it does not claim the DMRG state is the exact ground state or replace the certified full-CAS result.
