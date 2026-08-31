# [4Fe–4S]

## A. What is the problem?

This is the largest benchmark in the portfolio: 54 active electrons in 36 spatial orbitals, or 72 spin orbitals, in the singlet sector with 27 alpha and 27 beta electrons.

- `NORB = 36`
- `NELEC = 54`
- `Nα = Nβ = 27`, `M_S = 0`
- `dim(H_MS=0) = choose(36,27)^2 = 8,862,957,169,158,400`

That determinant space is far beyond a straightforward full-CAS calculation on ordinary hardware. The central question is therefore how to build a compact, reproducible classical reference before interpreting quantum or hybrid results.

## B. Benchmark definition

| Property | Value |
|---|---|
| Hamiltonian ID | `4fe_4s_54e_36o` |
| Active space | CAS(54e,36o) |
| Sector | `Nα,Nβ = 27,27`; `MS2 = 0` |
| FCIDUMP SHA | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |
| QAT snapshot SHA | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

## C. Current answer

No certified project result has been established. The current best project value is a PT2 estimate from a selected-space calculation, so it is useful diagnostically but is not a variational energy.

| Quantity | Value |
|---|---|
| Our best exploratory value | **−327.0724849889 Ha** |
| External TrimCI benchmark | −327.175 Ha |
| Difference, ours − external | +102.515 mHa |
| Variational | No; PT2 estimate |
| Solver converged | No |
| Certified | No |
| Current state | Classical-first hold |

The next gate is a persisted-vector classical baseline with independent replay, residual and sector checks. Quantum or hybrid comparisons remain premature until that gate is met.

## D. What methods did we try?

| Method | Best recorded value | Scale | Outcome |
|---|---:|---|---|
| TrimCI with PT2, `K=10k` | **−327.0724849889 Ha** | 10,000 selected determinants | Exploratory; not variational |
| DMRG/MPS pilot | — | `M=500` resource-limited pilot | Not promoted to a certificate |
| External TrimCI | −327.175 Ha | External reference | Accepted classical benchmark |
| External SQD with circuit/orbital optimization | −326.913 Ha | External reference | Accepted quantum/hybrid benchmark |
| Full-CAS FCI | — | Determinant space above | Not attempted at production scale |

## E. What did we learn?

- The classical baseline must come before a meaningful quantum comparison.
- A PT2 estimate is not a variational certificate and cannot be reported as one.
- Persisted vectors, residuals and resource measurements are essential at this scale.
- DMRG/MPS convergence and memory behavior need to be measured before extrapolating.
- This is the hard frontier of the portfolio, not a record-seeking extension of 2Fe–2S.

## F. Evidence

- [Canonical project state](../../results/project_state/CANONICAL_STATUS.json)
- [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Current status and certification gate](STATUS.md)
- [TrimCI exploratory summary](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json)
- [Results and claim boundaries](RESULTS.md)
- [Classical-first plan](PLAN.md)
- [Weekend campaign report](../../docs/weekend_budget_sqd/WEEKEND_FINAL_REPORT.md)
