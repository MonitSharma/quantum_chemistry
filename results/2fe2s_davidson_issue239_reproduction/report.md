# Phase A Davidson reproduction report

Classification: **EXACT_HASH_REPRODUCTION**

Hamiltonian SHA-256: `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`

| Method | Energy (Eh) | Residual (Eh) | Δ vs issue #239 (Eh) | Δ (mEh) | Δ (μEh) |
|---|---:|---:|---:|---:|---:|
| Our previous certified full-CAS | -116.60560899122787 | 9.524221e-05 | +1.291984e-07 | +1.291984e-04 | +1.291984e-01 |
| QAT issue #239 reference | -116.60560912042631 | 6.901558e-07 | +0.000000e+00 | +0.000000e+00 | +0.000000e+00 |
| Our Phase A reproduction | -116.60560912042631 | 6.901558e-07 | +0.000000e+00 | +0.000000e+00 | +0.000000e+00 |
| Block2 M=4000 | -116.60560651330825 |  | +2.607118e-06 | +2.607118e-03 | +2.607118e+00 |

Independent RDM energy: -116.60560912042477 Eh; absolute difference from direct Rayleigh energy: 1.535e-12 Eh.
Norm²: 0.999999999999999; ⟨S²⟩: 2.857e-09; energy variance: 4.763e-13 Eh².

The result is an explicit variational upper bound in the specified sector. The upstream solver's `converged=false` is expected, and the residual is not converted into a two-sided error bar.
