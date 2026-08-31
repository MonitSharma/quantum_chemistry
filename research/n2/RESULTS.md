# N₂ dissociation results

All tables use the accepted external classical HCI value at 3.00 Å, `−108.9614962 Ha`, as the reference for `Δ ref`. The programme does not yet have a single certified result across all nine geometries.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HCI, 3.00 Å, QAT issue 188 | −108.9614962 | 0 | — | — | External selected CI | Not recorded | Accepted classical reference |
| HI-VQE, 3.00 Å, QAT issue 115 | −108.9612287 | +0.268 | — | — | External hybrid | Not recorded | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| DMRG / MPS pilot, 3.00 Å | −108.9612723893 | +0.224 | Yes | No | M=1000 | Not recorded | Historical pilot; not a family certificate |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI, 3.00 Å | −108.9187268912 | +42.769 | Yes | No | K=10,000 | Not recorded | Current exploratory result |

## 4. DMRG calculations

The 3.00 Å DMRG/MPS value is a historical pilot and is not promoted as a result for the full geometry family. Runtime and convergence history were not retained in the canonical record.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HI-VQE, 3.00 Å | −108.9612287 | +0.268 | Not established | Not established | External QAT result | Not recorded | Comparison point |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Certified production result | — | — | — | — | Nine-geometry family | — | Not established |

Certification is blocked until each geometry has matched Hamiltonian provenance, sector checks, reproducible output, and an independently replayable result.

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Geometry and matched-comparison pilots | — | — | — | — | Nine geometry-indexed Hamiltonians | Recorded only in campaign artifacts | HPC pilots complete; production baseline absent |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| No closed campaign promoted | — | — | — | — | — | — | No negative result is canonicalized yet |

Evidence: [canonical status](../../results/project_state/CANONICAL_STATUS.json), [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), [TrimCI result](../../results/weekend_budget_sqd/n2_3p00_k10k/result.json).
