# 2Fe–2S results

All tables use the accepted external classical HCI value, `−116.605425 Ha`, as the reference for `Δ ref` unless the row is itself the external reference. Negative differences are lower energies than HCI.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HCI, QAT issue 187 | −116.605425 | 0 | — | — | External selected CI | Not recorded | Accepted classical reference |
| HI-VQE, QAT issue 114 | −116.6046821 | +0.743 | — | — | External hybrid | Not recorded | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| PySCF direct-spin-0 FCI replay | −116.6056089912 | −0.184 | Yes | No | Full CAS | HPC metadata in manifest | Best certified project result |
| DMRG / block2 | −116.6051498552 | +0.275 | Yes | No | M=1000 | Not recorded | Strong diagnostic |

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Orbital-optimized selected CI | −116.5789050364 | +26.520 | Yes | Yes, selected space | 53,158 determinants | Not recorded | Superseded by full CAS |
| Dice / SHCI | −116.5277641310 | +77.661 | Yes | No | 1,573,366 determinants | Memory-limited | Exploratory |

## 4. DMRG calculations

The DMRG row is listed in the classical table above because it is the only promoted DMRG value. It remains a diagnostic rather than a converged reference.

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HI-VQE | −116.6046821 | +0.743 | Not established | Not established | External QAT result | Not recorded | Comparison point |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Independent Rayleigh replay | −116.60560899122787 | −0.184 | Yes | No; residual `9.5242e−5 Ha` | Retained full-CAS vector | Peak RSS 71.9 GB | Certified one-sided variational result |

Evidence: [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json), [execution manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json).

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| FCI closeout | −116.6056089912 | −0.184 | Yes | No | 18 physical threads, one NUMA node, 90 GB cap | Recorded in execution manifest | Vector retained server-side |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| BUDGET-SQD recovery | −116.4213899080 | +184.035 | No | No | K=25,000 | Not recorded | Closed negative support/recovery result |

The certified energy is a one-sided variational statement, not an exact eigenvalue or two-sided FCI error bound. The full-CAS vector is retained as a calibration reference and is not committed to Git.
