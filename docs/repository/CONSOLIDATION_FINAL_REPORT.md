# Consolidation final report

Date: 2026-08-24

## Branches and history

- Initial GitHub branches: `main`, `autosqd`, five B6/B7/B8 research branches,
  and `research/weekend-budget-sqd-discovery`.
- Final GitHub branches: exactly `main`, `development`, `autosqd`.
- `main`: `78758b3dd3f107bab6eac414005fba418924c4a9` (unchanged).
- `development`: synchronization baseline
  `db96a2e242ab9f3ea452f28c69b8eb39b2b06e1e`; subsequent tip changes are
  documentation-only final-report updates.
- `autosqd`: `8a9e10cf35574d45f222ecfbea87e51ca7b630a3` (history unchanged).
- The unique main commit `78758b3 Updates on Plan` was merged into
  development by merge commit `d6755dccbf80df7fe669adb3a731fde7a950f7b0`.
- No merge conflicts occurred.

Deleted remote and local research branches:

`research/b6-server-freeze`, `research/b7-matched-controls`,
`research/b7-c4-strong-classical`, `research/b7-c5-attribution`,
`research/b8-performance`, and `research/weekend-budget-sqd-discovery`.

All five phase tips were proven ancestors of the weekend tip, with zero unique
commits on the old branches. Their scientific history remains reachable by
tags and commit SHA.

## Archival tags

| Tag | Target |
|---|---|
| `b6-server-freeze-final` | `cda09107c3f82066a7ff5c6e7a88c409fa48b934` |
| `b7-matched-controls-final` | `c45405d657adc9aa7e948b2aa77d35158bee62c4` |
| `b7-c4-strong-classical-final` | `4bbd7954bc2707ef45224dbbb3445e6ebf2c50cd` |
| `b7-final-closed-not-supported` | `57cb13b8f36a60fdd93a31c7a4db52c5b297acfa` |
| `b8-b9-final` | `427e51014a2b6a24f70bface042a244977b14116` |
| `weekend-budget-sqd-discovery-final` | `6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3` |
| `autosqd-legacy-v1` | `8a9e10cf35574d45f222ecfbea87e51ca7b630a3` |

All tags were pushed and their peeled GitHub targets were verified.

## Corrections made

- Added repository consolidation audit, branch policy, main promotion gate,
  canonical research status, HPC state, and merge audit.
- Replaced stale weekend COO language with bounded TrimCI Phase-0 plus
  orbital-optimization pilot language; explicitly marked it as not a full
  three-phase COO reproduction.
- Marked the supplied TrimCI reproduction `REPRODUCTION_FAILED /
  NOT VALIDATED_AGAINST_SUPPLIED_REFERENCE`.
- Reclassified N2 K50 as `ABORTED_BY_INVALID_NON_NESTED_GATE`; no rerun was
  performed.
- Distinguished upstream-reported variational energies from independently
  replayed energies and documented the missing wavefunction artifact.
- Corrected HPC chronology and literature implementation status.
- Replaced promotion logic that used a large absolute error to authorize larger
  K. K50 now needs evidence-based K10 improvement; K200 requires incremental
  improvement, healthy slope, no numerical issues, and a scientific question.

## Scientific status

- Best exploratory 2Fe2S: -116.52766829291882 Eh at 53,158 determinants,
  bounded Phase-0 + OrbOpt pilot, HOLD.
- Best exploratory N2 3.00 Å: -108.9187268911662 Eh at 10,512 determinants,
  TrimCI Phase-0 K10, with K50 aborted under the corrected gate.
- Best exploratory 4Fe4S: -326.78602425014503 Eh at 53,158 determinants,
  bounded Phase-0 + OrbOpt pilot, HOLD.
- B7: `CLOSED_NOT_SUPPORTED`.
- B9: 0 mHa improvement; stopped at the preregistered gate.
- Quantum status: HOLD/design-only. Provider calls, emulator HQCs, and
  physical QPU calls are all zero; no circuit was built or submitted.

## HPC and archives

The HPC repository is `/home/hclau/quantum_chem/quantinuum-challenge`. It was
audited at head `6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3` on the historical
weekend branch. Untracked B6/B7/B8/B9/weekend scientific result trees remain
untouched and classified for preservation. No chemistry process, scheduler job,
or crontab was active; only remote IDE services were running.

Verified archives, both passing `tar -tzf` readback:

- `~/quantum_chem/qat_b8_b9_20260821.tar.gz` —
  `0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5`.
- `~/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz` —
  `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`.

The HPC remote was updated from HTTPS to authenticated GitHub SSH. A post-push
`git fetch origin` succeeded, and `origin/development` resolves exactly to
`db96a2e242ab9f3ea452f28c69b8eb39b2b06e1e`. The server was intentionally not
switched because untracked scientific results require protection.

## Tests and readiness

- Focused cleanup/weekend tests: `7 passed`.
- WSL full suite: `147 passed, 2 failed, 19 deselected`.
- The two failures are environment-dependent mounted-Windows subprocess/path
  failures, not scientific validation failures. Native Windows collection also
  lacks PySCF; the WSL `.venv-qtm` environment has PySCF 2.14.0.

The repository is safe to resume ordinary development from `development`.
Before executing on HPC, configure GitHub authentication, fetch the exact
development SHA, and preserve the existing untracked result trees. The next
scientific task is a properly specified full TrimCI/COO reproduction with
independent Rayleigh replay—not a new quantum campaign.
