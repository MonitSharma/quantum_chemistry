# Repository Consolidation Audit

Audit date: 2026-08-24

## Scope and safety status

This audit was completed before branch or archive mutation. No experiment,
emulator, provider, QPU, or HQC action was performed. The local Windows
checkout was clean of untracked files. The HPC checkout contains untracked
scientific result trees; they must be preserved and must not be removed by
`git clean`, reset, or recursive deletion.

## Branch inventory

| Branch | Head | Parent relationship / ancestry | Unique vs weekend line? | Tagged or to tag | Safe to delete after tagging? | Scientific purpose |
|---|---|---|---|---|---|---|
| `main` | `78758b3dd3f107bab6eac414005fba418924c4a9` | Diverges from research line; one unique commit | No unique research-line loss; unique main commit must be merged into `development` | Stable branch | No; retained | Stable project baseline |
| `autosqd` | `8a9e10cf35574d45f222ecfbea87e51ca7b630a3` | Independent long-lived line | Intentionally isolated | Legacy tag to add | No; retained | AutoSQD prototype/replay/policy work |
| `research/b6-server-freeze` | `cda09107c3f82066a7ff5c6e7a88c409fa48b934` | Ancestor of weekend head | No | `b6-server-freeze-final` | Yes, after tag/push | B6 server recovery infrastructure |
| `research/b7-matched-controls` | `c45405d657adc9aa7e948b2aa77d35158bee62c4` | Ancestor of weekend head | No | `b7-matched-controls-final` | Yes, after tag/push | B7 matched classical controls |
| `research/b7-c4-strong-classical` | `4bbd7954bc2707ef45224dbbb3445e6ebf2c50cd` | Ancestor of weekend head | No | `b7-c4-strong-classical-final` | Yes, after tag/push | B7 C4 ASCI/CIPSI control |
| `research/b7-c5-attribution` | `57cb13b8f36a60fdd93a31c7a4db52c5b297acfa` | Ancestor of weekend head | No | Existing `b7-final-closed-not-supported` | Yes, after tag validation/push | B7 C5 attribution and closeout |
| `research/b8-performance` | `427e51014a2b6a24f70bface042a244977b14116` | Ancestor of weekend head | No | `b8-b9-final` | Yes, after tag/push | B8/B9 lineage and productivity analysis |
| `research/weekend-budget-sqd-discovery` | `6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3` | Cumulative B6→B9→weekend line | N/A | `weekend-budget-sqd-discovery-final` | Yes, after `development` is pushed and verified | Weekend QAT/TrimCI bounded pilot and final decision |

GitHub currently exposes exactly the above eight branches. The target after
consolidation is `main`, `development`, and `autosqd`.

## Ancestry proof

The following checks all returned success (`git merge-base --is-ancestor`):

```text
research/b6-server-freeze          -> research/weekend-budget-sqd-discovery
research/b7-matched-controls       -> research/weekend-budget-sqd-discovery
research/b7-c4-strong-classical    -> research/weekend-budget-sqd-discovery
research/b7-c5-attribution         -> research/weekend-budget-sqd-discovery
research/b8-performance            -> research/weekend-budget-sqd-discovery
```

Each old phase branch has zero commits in
`research/weekend-budget-sqd-discovery..<phase-branch>`. The weekend line is
therefore the cumulative research history and is the source for `development`.

`main` has one commit not in the weekend line:
`78758b3 Updates on Plan`. It must be merged into `development` with a
non-fast-forward merge while keeping `main` unchanged.

## Existing tag verification

`b7-final-closed-not-supported` resolves to
`57cb13b8f36a60fdd93a31c7a4db52c5b297acfa`, as required. It must not move.

## HPC state and untracked data

Remote repository: `/home/hclau/quantum_chem/quantinuum-challenge`.

The HPC checkout was on
`research/weekend-budget-sqd-discovery` at
`6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3`, with tracked status clean and
untracked result trees under B6, B7, B8, B9, and weekend directories. These
are archived/large scientific outputs and are preservation-sensitive. They
are not evidence of an active computation; the earlier process audit found no
chemistry process or scheduler job under the account.

Verified immutable HPC archives:

| Archive | SHA-256 | Readback |
|---|---|---|
| `~/quantum_chem/qat_b8_b9_20260821.tar.gz` | `0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5` | `tar -tzf` passed |
| `~/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz` | `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222` | `tar -tzf` passed |

## Decision

The ancestry and archive checks pass. It is safe to create archival tags and
`development`, provided the HPC untracked result trees remain untouched and
the `main` merge is handled file-by-file.
