# [4Fe–4S] results

All tables use the accepted external classical TrimCI value, `−327.175 Ha`, as the reference for `Δ ref`.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI, QAT issue 58 | −327.175 | 0 | — | — | External selected CI | Not recorded | Accepted classical reference |
| SQD with circuit/orbital optimization, QAT issue 8 | −326.913 | +262.000 | — | — | External hybrid | Not recorded | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI with PT2 | −327.0724849889 | +102.515 | No; PT2 estimate | No | K=10,000 selected determinants | Not recorded | Best exploratory project value |
| DMRG / MPS pilot | — | — | Yes | No | M=500 | Resource-limited | Not promoted |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI with PT2, K=10k | −327.0724849889 | +102.515 | No; PT2 estimate | No | 10,000 selected determinants | Not recorded | Exploratory; not a certificate |

## 4. DMRG calculations

The M=500 DMRG/MPS pilot is retained as a resource diagnostic. No converged energy is promoted in the canonical record.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SQD with circuit/orbital optimization | −326.913 | +262.000 | Not established | Not established | External QAT result | Not recorded | Comparison point |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Certified production result | — | — | — | — | Full CAS | — | Not established |

The PT2 value cannot serve as a one-sided variational certificate. The next gate is a persisted-vector classical baseline with independent replay, residual, sector checks, and resource accounting.

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI K=10k / DMRG M=500 pilots | — | — | — | No | Large-CAS exploratory pilots | Recorded in campaign artifacts | Classical-first hold |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| No closed campaign promoted | — | — | — | — | — | — | No negative result is canonicalized yet |

Evidence: [canonical status](../../results/project_state/CANONICAL_STATUS.json), [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), [TrimCI summary](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json).
