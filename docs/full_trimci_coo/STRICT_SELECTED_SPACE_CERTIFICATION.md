# Strict selected-space certification

Status: **STRICT_REDIAL_PASS**

The frozen determinant lists from the prior full-COO/replay artifacts were
reused without search, trimming, orbital changes, or basis changes. Each
projected Hamiltonian was rebuilt from the persisted final integrals and
diagonalized with `scipy.linalg.eigh(driver=evr, subset_by_index=[0,0])` on the
HPC execution mirror. The strict target is a residual norm no larger than
`1e-8`; all completed cases are below `1e-12`. The strict energy is required
to be no higher than the prior variational energy; all completed cases pass.

| case | basis | old E (Eh) | strict E (Eh) | delta (mHa) | old residual | strict residual | input SHA |
|---|---:|---:|---:|---:|---:|---:|---|
| 4Fe4S K10k | 10,000 | -327.0426859012167 | -327.0427023211641 | -0.016420 | 1.7352e-3 | 5.03e-13 | `6ab501c8…` |
| 2Fe2S K10k | 10,000 | -116.4316186193654 | -116.4316305196637 | -0.011900 | 2.2280e-3 | 7.33e-14 | `e95634a8…` |
| N₂ 1.10 Å K1k | 1,000 | -108.9237744729388 | -108.9237783140978 | -0.003841 | 1.3827e-3 | 6.89e-14 | `af0a4908…` |
| N₂ 2.00 Å K1k | 1,000 | -108.9172773504140 | -108.9172780052029 | -0.000655 | 7.5760e-4 | 9.95e-14 | `f36afb43…` |

The original four cases use the synchronized execution SHA
`1c5196177c41d1700caf2dd802aa41aeece656b9`; the 4Fe certificate was rerun
under `faf2dc4e51554ff005d16e31ff8eeadf055d1f35`. The two diagnostic cases
were strictly certified under `93bcf85774b6f2c5352ced5fd73aab0a827e5a81`.
The complete machine-readable certificates and
logs are stored beside each source result as
`STRICT_REDIAL_CERTIFICATE.json` and `STRICT_REDIAL_LOG.txt`; the first-pass
certificates are preserved as `*_PRE_FIX.json`/`*_PRE_FIX.txt`.

These values replace the looser Davidson-vector replay energies for future
selected-space comparisons. They do not resolve the separate 4Fe4S external
comparability question and do not authorize provider, emulator, QPU, or HQC
access.
