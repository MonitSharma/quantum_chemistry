# Live-QAT 4Fe4S reproduction decision

Status: **4FE4S_REPRODUCTION_HOLD_PENDING_COMPARABILITY**

The full three-phase COO production run completed on HPC from the refreshed
live-QAT FCIDUMP. The production result is preserved. The raw independent
project-side certificate is fail-closed under the generic residual rule, but
the upstream solver log independently shows that the same residual was the
declared energy-tolerance stopping diagnostic.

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
The raw residual is above the generic `2e-6` threshold, but the production
log shows the final Davidson block explicitly stopped on `energy_tol` with
`|dE|=3.99e-6 Eh` and `|r|=1.74e-3`; the independent replay reproduces that
same residual. This supports `PASS_JUSTIFIED_FOR_REPLAY`, recorded in
`RESIDUAL_QUALIFICATION.json`, but not a strict residual pass.

The overall target-system gate remains HOLD pending reconciliation with the
public nominal-scale reference (approximately `-326.913 Eh`) and the exact
full-COO comparability convention. The observed variational energy is
`-327.0426859012167 Eh`, a material `129.686 mEh` below that nominal value.

The live-QAT audit identifies the published references as method/scale-
specific external entries: TrimCI at approximately `1e4` determinants is
`-326.913 Eh`, while a much larger approximately `6e7` TrimCI result is
`-327.175 Eh`. There is no published full-COO 10k reference in the retained
snapshot. The present value lies between those entries, but that bracket alone
does not establish an apples-to-apples reproduction. The hold is therefore a
comparability limitation, not evidence that the replay or the variational
energy is numerically invalid.

## Gate consequence

Per the program specification, do not promote this case to
`4FE4S_TRIMCI_REPRODUCTION_PASS` and do not begin the 2Fe2S performance ladder
until the comparability issue is resolved. No provider, emulator, QPU, or HQC
call was made.

## Protocol deviation record

Subsequent 2Fe2S and N2 exploratory work proceeded before this 4Fe4S
comparability hold was resolved. This was a **PROTOCOL_DEVIATION** from the
sequence stated above. Those downstream results are retained with their own
input hashes, execution SHAs, and gates; they must not be described as
evidence that the 4Fe4S comparability question was resolved.

Compact evidence is mirrored under
`results/full_trimci_coo/qat_4fe4s_k10k/`.

The JSON certificate’s `project_git_commit` field is null because the detached
command was launched outside the repository working directory; the exact
validator SHA above is retained from the synchronized execution mirror and
must be treated as the authoritative provenance record for this post-process.
