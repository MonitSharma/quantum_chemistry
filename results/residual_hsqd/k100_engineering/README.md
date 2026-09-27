# K_C=100 RC-HSQD engineering pass

Status: **ENGINEERING ONLY; NO QUANTUM PROPOSER; NO ORACLE ACCESS**

Core construction: one-iteration prospective ASCI from the pinned Hamiltonian (`core_size=100`, `search_size=500`, seed 0). Coefficients were obtained by rediagonalizing that selected core.

Command: `.venv/bin/python scripts/analysis/run_residual_hsqd_offline.py --system results/fe2s2_classical/fe2s2_40q_rhf_basis.npz --output results/residual_hsqd/k100_engineering --budgets 25 50 100 --pair-candidate-cap 20000 --samples-per-spin 512`

- Hamiltonian NPZ SHA-256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`
- ASCI core hash: `61d5f36f35a3181493d4a04eba9fab5508f1d5efc3cd25722dccb5e441c2c0b2`
- Feature hash: `e7928f19a94aded26bf942e8684646a6a78322b21fb439e0b7b6fb2eb19ff994`
- Core energy: `-116.302629045151 Eh`
- External residual norm before augmentation: `0.232845584 Eh`
- External candidates aggregated before the proposer boundary: `457277`
- ASCI construction: `57.015 s`; exact core rediagonalization: `0.449 s`
- End-to-end wall time: `82.924 s`; process peak RSS: `240.0 MB`
- Residual norm after augmentation: not computed in this bounded runner.

| Proposer | B | Returned | Pairs | Sampling wall/CPU (s) | Pairing (s) | Screening (s) | Rediagonalization wall/CPU (s) | E_aug (Eh) | G(B) (mEh) | Peak RSS (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 25 | 25 (ok) | 25 / 20000 | 0.0059 / 0.0059 | 0.000032 | 0.000036 | 0.628 / 0.618 | -116.302629045151 | -0.000000 | 240.0 |
| random | 50 | 50 (ok) | 50 / 20000 | 0.0059 / 0.0059 | 0.000047 | 0.000060 | 0.740 / 0.736 | -116.302629045151 | 0.000000 | 240.0 |
| random | 100 | 100 (ok) | 100 / 20000 | 0.0059 / 0.0059 | 0.000079 | 0.000118 | 1.091 / 1.088 | -116.302629045151 | -0.000000 | 240.0 |
| matched_feature_classical | 25 | 25 (ok) | 26 / 20000 | 0.4114 / 0.4080 | 0.000030 | 0.000034 | 0.759 / 0.759 | -116.317890465355 | 15.261420 | 240.0 |
| matched_feature_classical | 50 | 50 (ok) | 51 / 20000 | 0.4114 / 0.4080 | 0.000054 | 0.000062 | 1.118 / 1.119 | -116.322451602262 | 19.822557 | 240.0 |
| matched_feature_classical | 100 | 100 (ok) | 102 / 20000 | 0.4114 / 0.4080 | 0.000099 | 0.000124 | 1.961 / 1.963 | -116.326327394393 | 23.698349 | 240.0 |

Every arm used 512 alpha and 512 beta samples. All six rows returned exact B with no fallback. The sector-valid random floor had effectively zero gain in this one-seed run; the matched-feature classical proposer gained variational energy. These figures only confirm the pipeline and do not establish quantum utility or advantage.

The K_C=1000 configuration is frozen in [`research/2fe2s/hybrid/RESIDUAL_HSQD_PREREGISTRATION.json`](../../../research/2fe2s/hybrid/RESIDUAL_HSQD_PREREGISTRATION.json). Its 20,000-pair cap is justified by bounded heap traversal and a 20× primary-budget ceiling. The K_C=1000 primary run was not executed.
