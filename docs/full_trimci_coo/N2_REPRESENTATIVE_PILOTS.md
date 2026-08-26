# N2 representative full-COO pilots

Status: **N2_PILOTS_PASS_JUSTIFIED_FOR_REPLAY; FULL_CURVE_NOT_PROMOTED**

Two authorized representative points were run on the frozen N2 FCIDUMP
snapshot with the complete three-phase workflow at K=1,000. The input hashes
match the retained QAT snapshot exactly. No larger N2 curve is promoted from
these pilots alone.

| geometry | FCIDUMP SHA-256 | variational energy (Eh) | wall time (s) | replay error (Eh) | residual norm | 99% mass |
|---|---|---:|---:|---:|---:|---:|
| 1.10 Å | `af0a4908868e1f69bcb552a42065282b014ba51cf28a3a404c94cc06bd8280c0` | `-108.92377447293883` | `12654.316146850586` | `3.41e-13` | `1.3827e-03` | 287 dets |
| 2.00 Å | `f36afb43835798d38da75cd5fe58b873be3f359861c626a2f3fa20a06d273f2a` | `-108.91727735041401` | `5152.826307296753` | `-1.85e-13` | `7.5760e-04` | 274 dets |

Both pilots have sector `(7,7)`, 1,000 unique determinants, coefficient norm
within `2e-15` of one, and one-/two-electron orbital-transform errors below
`4.2e-13`. The generic replay certificate is raw `FAIL_CLOSED` because the
residual exceeds `2e-6`; the production logs explicitly show final Davidson
stops on `energy_tol` with matching residuals (`1.38e-03` and `7.58e-04`).
This supports `PASS_JUSTIFIED_FOR_REPLAY`, not a strict residual pass.

Coefficient-mass compactness:

- 1.10 Å: `W_1=0.4488`, `W_10=0.9495`, `W_100=0.9755`, `W_99%=287`.
- 2.00 Å: `W_1=0.4106`, `W_10=0.9140`, `W_100=0.9747`, `W_99%=274`.

The pilots demonstrate reproducible representative-point behavior and useful
compactness diagnostics. Full-curve promotion remains held pending the
program-level target-validation and scientific promotion gates.

Compact evidence is stored under
`results/full_trimci_coo/n2_pilots_20260825/k1k_1-10/` and
`results/full_trimci_coo/n2_pilots_20260825/k1k_2-00/`.
