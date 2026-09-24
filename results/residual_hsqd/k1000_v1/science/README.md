# RC-HSQD-v1 K_C=1000 science report

**Status: complete; prospective offline study frozen.** Results are reported first for the preregistered primary panel and separately for the independent replication panel. Ten-seed results are descriptive only. No oracle evaluation was performed.

## Repository chronology

| Commit | Purpose |
|---|---|
| `2101616` | Exact projected solver remediation, resource gate PASS |
| `25a4271` | Frozen-science runner and tests |
| `1d635ad` | All proposal streams and decoded supports frozen; no augmented energies |
| `7f71247` | Authorization/freeze integrity guards |
| `8b0d8f2` | Separate authorization for the frozen offline science panel |
| `93afc79` | Primary three-seed results |
| `560390e` | Seven-seed replication results |

Branch: `2fe2s-quantum`. The original historical HOLD at `81972ee` remains unchanged.

## Frozen inputs

- Hamiltonian SHA256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`
- Core determinant set hash: `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`
- Ordered core hash: `194eee3e31c832c95c843eb963142a756f2252e414cce597877c48cf02d7272c`
- Feature hash: `770e293cd8b5401227f7968ac79476fa38110181f2ac3a7086927f2f574c0b59`
- E_core: `-116.328942352818 Eh`; residual `1.771e-13 Eh`
- Proposal freeze: `15eb3c14b638cf8098a2d8b9f9b9e0bde897c0d59b453b519a516b9ee6403a4c`; 200 rows, zero shortfalls, all supports replay-validated before energy calculations.

Feature extraction was performed once from the frozen K=1000 core: external residual construction 57.20 s, 1,756,963 external candidates, residual norm 0.221836 Eh; occupation/pair aggregation 13.82 s, excitation classification 51.39 s, feature compression 66.08 s. The aggregate feature artifact exposes no determinant-level residuals to proposer APIs.

## Primary panel: seeds 20261001–20261003

| B | X_Q mean ± SD (mEh) | median | range | signs (+/0/−) | X_coh mean ± SD (mEh) | median | range | signs (+/0/−) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | -3.968 ± 0.950 | -4.362 | -4.659 to -2.885 | 0/0/3 | -3.968 ± 0.950 | -4.362 | -4.659 to -2.885 | 0/0/3 |
| 250 | -4.990 ± 0.606 | -5.170 | -5.485 to -4.314 | 0/0/3 | -4.990 ± 0.606 | -5.170 | -5.485 to -4.314 | 0/0/3 |
| 500 | -5.071 ± 0.812 | -5.062 | -5.888 to -4.264 | 0/0/3 | -5.071 ± 0.812 | -5.062 | -5.888 to -4.264 | 0/0/3 |
| 1000 | -5.159 ± 1.031 | -5.125 | -6.207 to -4.146 | 0/0/3 | -5.105 ± 1.112 | -5.125 | -6.207 to -3.983 | 0/0/3 |

### Primary paired seed values (mEh)

| B | Seed | G_RC | G_C | X_Q | X_coh |
|---:|---:|---:|---:|---:|---:|
| 100 | 20261001 | 30.074 | 32.958 | -2.885 | -2.885 |
| 100 | 20261002 | 30.060 | 34.719 | -4.659 | -4.659 |
| 100 | 20261003 | 30.070 | 34.432 | -4.362 | -4.362 |
| 250 | 20261001 | 30.257 | 34.570 | -4.314 | -4.314 |
| 250 | 20261002 | 30.315 | 35.484 | -5.170 | -5.170 |
| 250 | 20261003 | 30.192 | 35.678 | -5.485 | -5.485 |
| 500 | 20261001 | 30.666 | 34.930 | -4.264 | -4.264 |
| 500 | 20261002 | 30.760 | 35.822 | -5.062 | -5.062 |
| 500 | 20261003 | 30.520 | 36.408 | -5.888 | -5.888 |
| 1000 | 20261001 | 31.329 | 35.475 | -4.146 | -3.983 |
| 1000 | 20261002 | 31.443 | 36.568 | -5.125 | -5.125 |
| 1000 | 20261003 | 30.999 | 37.206 | -6.207 | -6.207 |

## Replication panel: seeds 20261004–20261010

| B | X_Q mean ± SD (mEh) | median | range | signs (+/0/−) | X_coh mean ± SD (mEh) | median | range | signs (+/0/−) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | -3.636 ± 0.661 | -3.556 | -4.410 to -2.615 | 0/0/7 | -3.506 ± 0.929 | -3.556 | -4.410 to -1.709 | 0/0/7 |
| 250 | -5.092 ± 0.522 | -5.321 | -5.462 to -3.992 | 0/0/7 | -5.092 ± 0.522 | -5.321 | -5.462 to -3.992 | 0/0/7 |
| 500 | -4.926 ± 0.528 | -5.118 | -5.275 to -3.801 | 0/0/7 | -4.926 ± 0.528 | -5.118 | -5.275 to -3.801 | 0/0/7 |
| 1000 | -5.058 ± 0.243 | -5.030 | -5.456 to -4.771 | 0/0/7 | -4.870 ± 0.434 | -4.837 | -5.456 to -4.218 | 0/0/7 |

### Replication paired seed values (mEh)

| B | Seed | G_RC | G_C | X_Q | X_coh |
|---:|---:|---:|---:|---:|---:|
| 100 | 20261004 | 30.038 | 34.346 | -4.308 | -4.308 |
| 100 | 20261005 | 30.042 | 33.354 | -3.312 | -3.312 |
| 100 | 20261006 | 30.071 | 33.241 | -3.169 | -3.169 |
| 100 | 20261007 | 30.016 | 32.631 | -2.615 | -1.709 |
| 100 | 20261008 | 30.067 | 34.477 | -4.410 | -4.410 |
| 100 | 20261009 | 30.025 | 34.104 | -4.079 | -4.079 |
| 100 | 20261010 | 30.035 | 33.592 | -3.556 | -3.556 |
| 250 | 20261004 | 30.161 | 35.520 | -5.359 | -5.359 |
| 250 | 20261005 | 30.178 | 35.641 | -5.462 | -5.462 |
| 250 | 20261006 | 30.276 | 34.268 | -3.992 | -3.992 |
| 250 | 20261007 | 30.216 | 35.534 | -5.317 | -5.317 |
| 250 | 20261008 | 30.163 | 35.022 | -4.859 | -4.859 |
| 250 | 20261009 | 30.168 | 35.499 | -5.331 | -5.331 |
| 250 | 20261010 | 30.167 | 35.487 | -5.321 | -5.321 |
| 500 | 20261004 | 30.525 | 35.748 | -5.222 | -5.222 |
| 500 | 20261005 | 30.799 | 35.917 | -5.118 | -5.118 |
| 500 | 20261006 | 30.689 | 34.490 | -3.801 | -3.801 |
| 500 | 20261007 | 30.505 | 35.756 | -5.250 | -5.250 |
| 500 | 20261008 | 30.559 | 35.296 | -4.737 | -4.737 |
| 500 | 20261009 | 30.492 | 35.767 | -5.275 | -5.275 |
| 500 | 20261010 | 30.551 | 35.626 | -5.075 | -5.075 |
| 1000 | 20261004 | 31.190 | 36.219 | -5.030 | -4.837 |
| 1000 | 20261005 | 31.334 | 36.790 | -5.456 | -5.456 |
| 1000 | 20261006 | 31.644 | 36.415 | -4.771 | -4.218 |
| 1000 | 20261007 | 31.245 | 36.072 | -4.828 | -4.828 |
| 1000 | 20261008 | 31.201 | 36.234 | -5.034 | -4.464 |
| 1000 | 20261009 | 31.042 | 36.335 | -5.294 | -5.294 |
| 1000 | 20261010 | 31.198 | 36.191 | -4.993 | -4.993 |

## All proposal families: gains by B

Mean ± sample SD in mEh.

| Family | B | Primary | Replication |
|---|---:|---:|---:|
| RC-HSQD-v1 | 100 | 30.068 ± 0.007 | 30.042 ± 0.020 |
| RC-HSQD-v1 | 250 | 30.255 ± 0.061 | 30.190 ± 0.042 |
| RC-HSQD-v1 | 500 | 30.649 ± 0.121 | 30.588 ± 0.113 |
| RC-HSQD-v1 | 1000 | 31.257 ± 0.230 | 31.265 ± 0.189 |
| Dephased Givens | 100 | 34.036 ± 0.945 | 33.548 ± 0.937 |
| Dephased Givens | 250 | 35.244 ± 0.591 | 35.281 ± 0.489 |
| Dephased Givens | 500 | 35.720 ± 0.744 | 35.514 ± 0.491 |
| Dephased Givens | 1000 | 36.362 ± 0.963 | 36.135 ± 0.361 |
| Feature spin-swap | 100 | 30.404 ± 4.335 | 30.353 ± 2.814 |
| Feature spin-swap | 250 | 32.341 ± 2.254 | 33.004 ± 1.848 |
| Feature spin-swap | 500 | 32.575 ± 2.170 | 33.647 ± 1.704 |
| Feature spin-swap | 1000 | 35.694 ± 0.310 | 35.433 ± 1.290 |
| Ordinary half-space | 100 | 0.034 ± 0.024 | 0.008 ± 0.011 |
| Ordinary half-space | 250 | 0.046 ± 0.030 | 0.232 ± 0.577 |
| Ordinary half-space | 500 | 0.062 ± 0.024 | 0.259 ± 0.577 |
| Ordinary half-space | 1000 | 0.066 ± 0.026 | 1.135 ± 2.872 |
| Sector random | 100 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| Sector random | 250 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| Sector random | 500 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| Sector random | 1000 | 0.000 ± 0.000 | 0.000 ± 0.000 |

## Combined ten-seed descriptive contrasts

| B | X_Q mean ± SD | median | min to max | 95% t CI | positive/negative | X_coh mean ± SD | median | min to max | 95% t CI | positive/negative |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | -3.735 ± 0.719 | -3.818 | -4.659 to -2.615 | [-4.250, -3.221] | 0/10 | -3.645 ± 0.908 | -3.818 | -4.659 to -1.709 | [-4.295, -2.995] | 0/10 |
| 250 | -5.061 ± 0.515 | -5.319 | -5.485 to -3.992 | [-5.430, -4.692] | 0/10 | -5.061 ± 0.515 | -5.319 | -5.485 to -3.992 | [-5.430, -4.692] | 0/10 |
| 500 | -4.969 ± 0.581 | -5.097 | -5.888 to -3.801 | [-5.385, -4.554] | 0/10 | -4.969 ± 0.581 | -5.097 | -5.888 to -3.801 | [-5.385, -4.554] | 0/10 |
| 1000 | -5.088 ± 0.527 | -5.032 | -6.207 to -4.146 | [-5.465, -4.711] | 0/10 | -4.940 ± 0.643 | -4.915 | -6.207 to -3.983 | [-5.400, -4.481] | 0/10 |

## Interpretation

**The positive K_C=100 signal did not reproduce at K_C=1000.** The K_C=100 engineering primary seeds had mean X_Q of +0.543 mEh at B=50 and +1.500 mEh at B=100. At K_C=1000, X_Q is negative for every primary seed and every replication seed at all four budgets.

The seven-seed replication agrees in sign with the primary panel and has similar effect magnitude. RC-HSQD-v1 is below the matched classical comparator by about 3.6–5.1 mEh on average in replication and 4.0–5.2 mEh in the primary panel. Its gain is also below the dephased-Givens gain for every seed and B; thus this frozen v1 experiment shows no incremental coherent utility at K=1000. The negative contrast is several times larger than within-panel seed SD, though the seed counts remain small.

The contrast becomes more negative from B=100 to B=250 and remains near −5 mEh thereafter; it does not trend toward a coherent advantage at larger budgets. Ordinary half-space and sector-random supports yield nearly zero gain, while feature spin-swap and dephased Givens yield much larger gains. The result is consistent with the value of residual-conditioned sampling, but the coherent circuit did not retain that value as well as the dephased control.

No support shortfalls occurred. All methods used 512 samples per spin, the same seed-specific reference manifest where applicable, the same frequency-product decoder, tie breaking, novelty filter, cap 20,000, and exact B ladder. Low cross-method Jaccard overlap is expected from different proposal distributions; there is no observed decoder or budget asymmetry that selectively advantages a control.

## Resources and numerical acceptance

- Core ASCI generation: 44.63 s; H_CC build: 1.21 s; core solve: 0.025 s.
- Proposal generation: 27.60 s over 50 seed/family streams; decoding: 0.20 s total.
- Fifty maximum H_CA/H_AA builds: 183.72 s; 200 CSR conversions: 2.00 s; eigensolves: 8.20 s.
- Sum of recorded stage wall components: 456.2 s (7.6 min); maximum observed RSS: 803 MB.
- All 200 projected solves used `csr_numba` at tolerance 1e-9 and passed explicit residual acceptance. Per-row residuals are in the result manifests.
- Post-augmentation full residual norms were omitted uniformly because a single K=1000 external-residual pass took 57 s; evaluating 200 augmented states would add substantial work.

## Limitations and contamination boundary

- RC-HSQD-v1 uses Givens rotations only. Acting on a Slater determinant, this remains fermionic Gaussian evolution and is efficiently classically simulable; the local sparse simulator is cheap.
- A positive X_Q would indicate coherent proposal utility under this protocol, not quantum computational advantage. This result is negative, and no quantum advantage is demonstrated.
- 2Fe–2S is classically tractable. The selected-CI core is a fixed one-iteration ASCI proposal set, not converged ASCI.
- No retained full-CAS amplitudes or Tracker #239 vector were accessed; no oracle tuning was performed.
- No provider, cloud, emulator, hardware, HQC, HPC, or server job was used.

## Figures

![Gains by method](figures/A_G_by_method.png)

![Primary quantum utility contrast](figures/B_X_Q.png)

![Coherence contrast](figures/C_X_coh.png)

![Paired coherent/dephased view](figures/D_paired_coherence.png)

![Resource profile](figures/E_resource_profile.png)
