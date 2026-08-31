# 2Fe-2S results

## Accepted references

| Method | Energy (Eh) | Provenance |
|---|---:|---|
| HCI | `-116.605425` | QAT issue 187 |
| HI-VQE | `-116.6046821` | QAT issue 114 |

## Project result

| Result | Energy (Eh) | Variational | Converged | Residual | Evidence |
|---|---:|---|---|---:|---|
| PySCF direct_spin0 with independent Rayleigh replay | `-116.60560899122787` | yes | no | `9.524221061736138e-05` | [`RAYLEIGH_CERTIFICATE.json`](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json) |

The result is a one-sided variational bound. Its energy is stable at the reported precision, but no two-sided eigenvalue error bound is claimed without a defensible spectral gap.

## Data status

The normalized full-CAS vector is available on the server and linked by hash in the closeout certificate. It is intentionally not committed to Git. The vector, Hamiltonian hash, and replay metadata define the calibration reference for future selection studies.
