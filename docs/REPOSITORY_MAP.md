# Repository map

> **Updated 2026-08-29.** The programme has pivoted from quantum-sampling determinant
> discovery to exact classical solution of the QAT Hamiltonians. Current status lives in
> [`status/`](status/); see [`status/CAMPAIGN_LEDGER.md`](status/CAMPAIGN_LEDGER.md).

## Current documentation directories

| Path | Role |
|---|---|
| `docs/status/` | Current per-system status and the master campaign ledger |
| `docs/handoff/` | Self-contained HPC session prompts |
| `docs/reviews/` | Independent technical reviews |
| `docs/archive/` | Superseded plans and protocols, retained for provenance |

## Current classical campaign paths

| Path | Role | Status |
|---|---|---|
| `chemistry/validate/` | FCI and DMRG runners, certification scripts | Active |
| `scripts/residual_phase2/` | Streaming residual engine, nested expansion, replay drivers | Active |
| `results/classical_record_campaign/` | Live campaign ledgers, target ledger, expert writeup | Active evidence |


The repository contains two workflows and several generations of historical evidence. This map defines what is active on `main` and prevents old artifacts from being mistaken for current conclusions.

## Active BUDGET-SQD paths on `main`

| Path | Role | Status |
|---|---|---|
| `chemistry/budget_sqd/` | Fixed-budget determinant ranking, augmentation, and exact projected solver | Active scientific code |
| `scripts/validation/` | Deterministic analyses, physical gates, recovery, and validators | Active tooling |
| `results/budget_sqd_2fe2s/` | Frozen emulator package, figures, paper drafts, and ledgers | Primary evidence package |
| `results/budget_sqd_2fe2s/physical_h2/` | H2-1 smoke, HF control, forensic audit, v2 discovery, and v3 confirmation | Historical v2 closeout plus current v3 package |
| `results/qat_phase_b4_2fe2s/` | Mature Dice backend build/calibration, live Tracker snapshot, and sampler audit | Active zero-HQC B4 gate |
| `results/budget_sqd_2fe2s/physical_phase4/` | Program manifests, costing, and Helios/H2 preflight/submission records | Historical/operational provenance |
| `results/fe2s2_classical/` | Canonical `[2Fe-2S]` Hamiltonian and chemistry inputs | Frozen input data |
| `docs/` | Current methods, protocols, results index, and run instructions | Navigation and interpretation |
| `tests/` | Regression and provenance checks | Required before commits |

## Branch-specific paths

`autosqd` owns the AutoSQD development line and its overnight/adaptive artifacts. Files such as `autosqd_overnight_patch/` and `results/autosqd_*/` should be interpreted there, not as BUDGET-SQD evidence.

## Historical paths

`docs/archive/` contains old roadmaps, runbooks, and superseded plans. They are retained for provenance but are not current instructions. `results/historical/root_legacy/` contains supporting or historical studies formerly exposed at the repository root; the results index identifies the current source of truth.

## Evidence hierarchy

When documents disagree, use this order:

1. The active B4 decision and machine-readable artifacts under `results/qat_phase_b4_2fe2s/`.
2. The current results index and closeout reports under `docs/`.
3. Validation output from the repository scripts.
4. Older narrative reports and archived plans.

## File handling

Tracked scientific arrays are limited to canonical inputs and BUDGET-SQD raw sample arrays. Transient environments, scratch files, caches, and unrelated AutoSQD arrays remain ignored. The `.gitignore` rules and `docs/RESULTS_INDEX.md` document that boundary.
