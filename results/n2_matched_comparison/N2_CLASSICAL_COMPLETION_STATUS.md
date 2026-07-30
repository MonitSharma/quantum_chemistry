# N2 classical-first completion status

**Status date:** 2026-07-27

## Verdict

All feasible local N2 work required by the goal charter is complete. The
frozen Hamiltonians, circuit decisions, recovery policy, three-geometry
packages and cached samples are preserved. A new matched comparison now
evaluates the primary 16q Helios streams and classical proposals on the same
CAS(8e,8o) Hamiltonian, exact FCI reference and exact alpha/beta solver-space
shape.

The result supports a narrower claim than the original breakthrough thesis:

- the ideal Helios proposal is substantially better than random and
  HF-connected random proposals, and at 500 shots it also beats the
  Hamiltonian-diagonal selected-CI heuristic at the same 18x19 product shape
  (53.815 versus 91.633 mHa);
- realistic-noise plus frozen S-CORE broadens support and improves from 43.845
  mHa at the 100-shot prefix to 9.348 mHa at 500 shots;
- that broadened 500-shot solver space does **not** beat diagonal selected CI
  at the same 50x50 shape (9.348 versus 0.954 mHa).

Therefore N2 currently demonstrates useful sampling and recovery relative to
uninformed classical proposals, but it does not demonstrate
accuracy-per-determinant superiority over the strongest matched deployable
classical comparator. This negative result is thesis-critical: future claims
must include selected-CI construction cost or target regimes where exhaustive
diagonal ranking is unavailable, rather than ignoring this comparator.

## Matched evidence

| Mode/view | Prefix | Valid | Joint support | Product shape | Error | Matched diagonal-CI |
|---|---:|---:|---:|---:|---:|---:|
| ideal/postselected | 100 | 100.0% | 42 | 14x13 | 53.949 mHa | 204.825 mHa |
| ideal/postselected | 500 | 100.0% | 79 | 18x19 | 53.815 mHa | 91.633 mHa |
| noisy/postselected | 100 | 51.0% | 37 | 17x14 | 123.600 mHa | 94.914 mHa |
| noisy/S-CORE | 100 | 51.0% | 75 | 29x27 | 43.845 mHa | 2.561 mHa |
| noisy/postselected | 500 | 55.2% | 113 | 30x31 | 48.126 mHa | 2.495 mHa |
| noisy/S-CORE | 500 | 55.2% | 233 | 50x50 | 9.348 mHa | 0.954 mHa |

The 100-shot rows are deterministic acquisition-order prefixes of the
500-shot jobs, not independent executions. Both full executions cost 922.2
HQC historically. Their prefix HQC is not separately allocated. With only one
job per mode, replicate error variance is not estimable and remains null in
the machine-readable analysis.

The full retained MPS is CAS(14e,28o), not the reduced CAS(8e,8o) used here.
It is deliberately excluded rather than mislabeled as a matched comparator.
A reduced-basis MPS can be added on HPC only if it is generated from the exact
frozen 16q orbital basis.

## Provenance

- Reduced system SHA-256:
  `c69163f118534117291b20edb8330348bd44a6b6a95b71ce43e90b03e678adfc`.
- Frozen primary Helios manifest SHA-256:
  `4354e6fe159cf16b451fd445784aa59ebd27dcf4df6800f2d34eb21de9c1be3b`.
- Matched JSON SHA-256:
  `1598cdd6ce6687982f5c5e55f10cb89e5a081f3bc8195c2ef881eeef674aef20`.
- Prefix-analysis JSON SHA-256:
  `30a38fd259108fa80ef6ebde77d12cb5954bb78420a13e0222ccd34c123bce6e`.

The detailed rows are in `N2_MATCHED_COMPARISON.json`; the readable comparison
is `N2_MATCHED_COMPARISON.md`; deterministic prefix and variance records are in
`N2_HELIOS_PREFIX_ANALYSIS.json`.

## Completed local gates

- Frozen 24q reps2 and 28q reps3 finalists are unchanged.
- Frozen recovery remains HF initialization, one iteration, no cap, seed 0.
- Three geometry-specific 16q/24q references and the matched local response
  pilot remain complete. Canonical and DMRG-natural R=3.0 spaces remain
  separate.
- The 16q runner now namespaces independent replications without bypassing its
  duplicate guard. A noisy replicate requires its matching same-shot ideal
  record.
- The nested-prefix analyzer verifies system, manifest and raw-sample hashes
  and computes 100/500/2000 prefixes when present.
- The full CAS(14e,28o) M=1000 DMRG remains a valid non-converged variational
  bound. `docs/N2_HPC_CONTINUATION_PACKAGE.md` provides a forward-only
  M=250-2000 continuation on a >=128 GiB node; no laptop convergence claim is
  made.

## Remaining paid validation

N2 is not scientifically finished until the independently named ideal/noisy
replication and 2,000-shot response curve are complete within the central HQC
ledger. The exact frozen protocol and commands are in
`docs/N2_MATCHED_VALIDATION_PROTOCOL.md`. No Nexus job was submitted and no HQC
was spent while producing this completion package.
