# [4Fe–4S] results

All tables use the accepted external classical TrimCI value, `−327.175 Ha`, as the reference for `Δ ref`.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI, QAT issue 58 | −327.175 | 0 | Reported selected-CI reference | — | ~6.2×10⁷ determinants | Not recorded | Accepted external classical reference |
| SQD with circuit/orbital optimization, QAT issue 8 | −326.913 | +262.000 | Not established; projected | — | External hybrid | Not recorded | Accepted comparison point |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO strict replay | −327.0427023212 | +132.298 | Yes | Yes, selected space | K=10,000 selected determinants | 3,716 s | Best variational project value |
| TrimCI with EN-PT2 | −327.0724849889 | +102.515 | No; PT2 estimate | No | K=10,000 selected determinants | Not recorded | Lower diagnostic; not a certificate |
| DMRG / MPS pilot | — | — | Yes, finite-M in principle | No | M=500 | Resource-limited | Not promoted |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO strict replay, K=10k | −327.0427023212 | +132.298 | Yes | Yes, selected space | 10,000 selected determinants | 3,716 s | Replayable selected-space result |
| EN-PT2 diagnostic, K=10k | −327.0724849889 | +102.515 | No; PT2 estimate | No | 10,000 selected determinants | Not recorded | Exploratory; not a certificate |

## 4. DMRG calculations

The M=500 DMRG/MPS pilot is retained as a resource diagnostic. No converged energy is promoted in the canonical record.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| SQD with circuit/orbital optimization | −326.913 | +262.000 | Not established | Not established | External QAT result | Not recorded | Comparison point |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Strict selected-space replay | −327.0427023212 | +132.298 | Yes | Yes, selected space | K=10,000 | 3,716 s | Certified selected-space result; not full-CAS certification |
| Full-CAS production result | — | — | — | — | Full CAS | — | Not established |

The strict replay certifies the selected-space Rayleigh result, not the full-CAS ground-state energy. The PT2 value cannot serve as a one-sided variational certificate. The next gate is a scalable baseline with persisted vector, independent replay, residual, sector checks, and resource accounting.

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| TrimCI full-COO K=10k | −327.0427023212 | +132.298 | Yes | Yes, selected space | 10,000 determinants; peak RSS about 36.4 GiB in residual study | 3,716 s | Classical-first hold |
| DMRG M=500 pilot | — | — | Yes, finite-M in principle | No | M=500 | Resource-limited | Diagnostic only |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| No closed campaign promoted | — | — | — | — | — | — | No separate negative result is canonicalized |

Evidence: [canonical status](../../results/project_state/CANONICAL_STATUS.json), [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json), [strict selected-space certification](../../docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md), [TrimCI summary](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json).
