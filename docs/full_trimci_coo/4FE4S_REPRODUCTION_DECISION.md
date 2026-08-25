# Live-QAT 4Fe4S reproduction decision

Status: **4FE4S_REPRODUCTION_HOLD**

The full three-phase COO production run completed on HPC from the refreshed
live-QAT FCIDUMP. The production result is preserved, but the independent
project-side certificate is fail-closed under the current residual rule.

## Provenance

- FCIDUMP SHA-256:
  `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`
- Upstream TrimCI commit: `438dafd51c1680a67cdcf85f2dd96497e004540a`
- Validator execution SHA: `c042e2e7fc1ca41faf599b0c513d1308848b3451`
- Production label: `qat_4fe4s_k10k_public_effort04`
- Workflow: `FULL_COO`
- Actual determinant count: `10000`
- Both expansion phases: enabled
- Production wall time: `3716.114289 s`
- Variational energy: `-327.0426859012167 Eh`
- PT2 energy: `-327.0724849889195 Eh`

## Independent replay

The replay independently reconstructed the project-side Hamiltonian and
obtained:

- replay energy: `-327.0426859012163 Eh`
- replay minus reported energy: `3.9790393e-13 Eh`
- coefficient norm: `0.9999999999999991`
- determinant uniqueness: `true`
- sector: `(27,27)`
- one-body transform error: `7.8133262e-13`
- two-body transform error: `7.9962341e-13`
- unitarity error: `2.7696653e-09`
- residual norm: `1.7352120e-03`

The energy and orbital/integral transformations pass at numerical precision.
However, the residual is above the current explicit `2e-6` qualification
threshold. It is approximately `5.82%` of the `29.799 mEh` PT2 correction,
so it is not defensible to silently relabel this as a strict certification
pass. The result remains useful as a reproduced full-COO production artifact,
but target-system validity is held pending residual qualification or a new
solver-vector certification protocol.

## Gate consequence

Per the program specification, do not promote this case to
`4FE4S_TRIMCI_REPRODUCTION_PASS` and do not begin the 2Fe2S performance ladder
until the residual issue is resolved. No provider, emulator, QPU, or HQC call
was made.

Compact evidence is mirrored under
`results/full_trimci_coo/qat_4fe4s_k10k/`.

The JSON certificate’s `project_git_commit` field is null because the detached
command was launched outside the repository working directory; the exact
validator SHA above is retained from the synchronized execution mirror and
must be treated as the authoritative provenance record for this post-process.
