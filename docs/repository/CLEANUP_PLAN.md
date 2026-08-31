# Repository cleanup plan

## Objective

Make the repository navigable as one canonical portfolio with three benchmark programmes. A new researcher should be able to identify the problem, Hamiltonian, best references, project result, claim strength, methods, failures, next experiment, and reproducibility evidence from the README and the relevant `research/<problem>/` page.

## Phase 0: freeze and audit

Completed on branch `refactor/research-portfolio` from `development` at commit `6fb4dd7`:

- No scientific files or result paths were moved.
- The tracked-file inventory was generated before reorganization.
- Every inventory entry has a path, SHA-256, byte size, extension, category, system, temporal state, and scientific-status triage.
- Ambiguous classifications are retained as `shared` or `unknown` for manual review.

## Phase 1: canonical navigation

1. Keep `research/2fe2s/`, `research/n2/`, and `research/4fe4s/` as the human-facing programme entry points.
2. Make `results/project_state/CANONICAL_STATUS.json` the current-state source of truth.
3. Link exact evidence from `results/`, implementation from `scripts/` and `chemistry/`, and historical context from `docs/archive/`.
4. Add per-programme method summaries without copying or rewriting immutable result artifacts.

Root-level cleanup is complete on this branch. The root now exposes the README, configuration, and canonical code/test directories; legacy reports, diagnostics, approvals, and protocols are reached through `docs/` or `results/historical/root_legacy/`.

## Phase 2: audited migration

Migration is deferred until each candidate path has an inventory entry, a destination, a compatibility check, and a preservation decision. Historical directories may remain in place permanently when moving them would risk provenance loss or break reproducibility.

## Acceptance gates

- No tracked file is moved without a manifest update.
- SHA-256 values for immutable evidence remain unchanged.
- Canonical status validation passes.
- Existing scientific and infrastructure tests pass, excluding explicitly optional backends.
- Every redirected or superseded path has an entry in `LEGACY_PATHS.md`.
