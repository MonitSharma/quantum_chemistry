# [4Fe–4S]

## A. What is the problem?

This is the largest benchmark in the portfolio: 54 active electrons in 36 spatial orbitals, or 72 spin orbitals, in the singlet sector with 27 alpha and 27 beta electrons.

- `NORB = 36`
- `NELEC = 54`
- `Nα = Nβ = 27`, `M_S = 0`
- `dim(H_MS=0) = choose(36,27)^2 = 8,862,957,169,158,400`

That determinant space is far beyond a straightforward full-CAS calculation on ordinary hardware. The central question is how to build a compact, reproducible classical reference before interpreting quantum or hybrid results. At this scale, the practical bottleneck is representation and solver architecture, not simply choosing between quantum and classical labels.

## B. Benchmark definition

| Property | Value |
|---|---|
| Hamiltonian ID | `4fe_4s_54e_36o` |
| Active space | CAS(54e,36o) |
| Sector | `Nα,Nβ = 27,27`; `MS2 = 0` |
| FCIDUMP SHA | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |
| QAT snapshot SHA | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

## C. Current answer

No full-CAS or external-record result has been established by this project. We do have a strict, replayable variational result in a 10,000-determinant selected space, as well as a lower PT2 diagnostic from the same space.

| Method | Energy (Ha) | Variational? | Scale | Interpretation |
|---|---:|---|---|---|
| External SQD | ~−326.913 | Not established; projected | External QAT result | Quantum/hybrid comparison point |
| External TrimCI | −327.175 | Reported selected-CI reference | ~6.2×10⁷ determinants | Accepted external classical reference |
| Our TrimCI K=10k | **−327.0427023212** | **Yes** | 10,000 determinants | Strict selected-space replay; residual `5.03e−13` |
| Our PT2 diagnostic | −327.0724849889 | **No** | 10,000 determinants | Lower perturbative estimate; not a certificate |
| Our DMRG | — | Yes, finite-M in principle | M=500 pilot | No promoted energy in canonical record |

| Quantity | Value |
|---|---|
| Our best variational selected-space value | **−327.0427023212 Ha** |
| Our PT2 diagnostic | −327.0724849889 Ha |
| External TrimCI benchmark | −327.175 Ha |
| Difference, variational ours − external | +132.298 mHa |
| Variational | Yes, selected-space result |
| Solver converged | Yes for the selected space; not full-CAS |
| Certified | No full-CAS certification |
| Current state | Classical-first hold |

The 10k selected space is too small to approach the external reference. The next problem is scalable representation and solver architecture: distributed or streaming selected CI, stronger multireference proposals, and converged DMRG should be evaluated before another quantum campaign.

## D. What methods did we try?

| Method | Best recorded value | Scale | Outcome |
|---|---:|---|---|
| TrimCI full-COO, `K=10k` | **−327.0427023212 Ha** | 10,000 selected determinants | Strict replay; variational selected-space result |
| EN-PT2 diagnostic | −327.0724849889 Ha | 10,000 selected determinants | Non-variational diagnostic |
| DMRG/MPS pilot | — | `M=500` resource-limited pilot | Not promoted to a certificate |
| External TrimCI | −327.175 Ha | External reference | Accepted classical benchmark |
| External SQD with circuit/orbital optimization | −326.913 Ha | External reference | Accepted quantum/hybrid benchmark |
| Full-CAS FCI | — | Determinant space above | Not attempted at production scale |

## E. What did we learn?

- The classical baseline must come before a meaningful quantum comparison.
- The 10k selected space remains 132.298 mHa above the external reference; scale and representation are the central challenges.
- A PT2 estimate is not a variational certificate and cannot be reported as one.
- Persisted vectors, residuals and resource measurements are essential at this scale.
- DMRG/MPS convergence and memory behavior need to be measured before extrapolating.

## F. Evidence

- [Canonical project state](../../results/project_state/CANONICAL_STATUS.json)
- [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Current status and certification gate](STATUS.md)
- [Strict selected-space certification](../../docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md)
- [TrimCI exploratory summary](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json)
- [Results and claim boundaries](RESULTS.md)
- [Classical-first plan](PLAN.md)
- [Weekend campaign report](../../docs/weekend_budget_sqd/WEEKEND_FINAL_REPORT.md)
