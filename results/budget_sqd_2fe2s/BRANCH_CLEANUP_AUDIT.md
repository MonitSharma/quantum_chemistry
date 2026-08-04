# Branch cleanup audit

Date: 2026-08-04

## Branches before cleanup

`master`, `classical-baseline`, `n2-campaign`, `codex/budget-sqd-2fe2s-completion`, and `codex/budget-sqd-2fe2s-final-validation` were present locally and on origin.

## Safety and ancestry

- Working tree was clean before archival.
- `codex/budget-sqd-2fe2s-completion` tip `7d3e882b06b52ae0da95c0c981b84759c6c458ab` is an ancestor of the working branch.
- `n2-campaign` tip `1624a2fa7305db5cb66fb08679d6f686f2f70b79` is an ancestor of the working branch.
- `classical-baseline` tip `6c6b346a227cc9adb9dd1df00734d840e24c5a19` was not an ancestor; its unique merge history was identified as `6c6b346`, `b389a97`, `c789f33`, `3baab1a`, `5d3f343`, `97e04e6`, `219df8e`, and `f63b67e`.

## Tags created and verified on origin

- `archive/classical-baseline-2026-08-04` preserves the complete classical-baseline tip and unique history.
- `budget-sqd-pilot-08f136c` preserves the immutable pilot commit.
- `budget-sqd-phase2-0dcce8c` preserves the phase-two completion commit.

## Branches deleted

Remote and local copies of `classical-baseline`, `n2-campaign`, and `codex/budget-sqd-2fe2s-completion` were deleted only after tag verification.

## Branches remaining

Origin contains exactly `master` and `codex/budget-sqd-2fe2s-final-validation` (plus the symbolic `origin/HEAD -> origin/master`).

No unique history was lost: the completion and n2 tips are reachable from the working branch, and the unique classical-baseline history is preserved by the annotated archive tag.
