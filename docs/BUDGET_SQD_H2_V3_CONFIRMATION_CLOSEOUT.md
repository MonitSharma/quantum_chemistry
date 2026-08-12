# BUDGET-SQD H2-1 v3 confirmation closeout

Status: **interim — confirm-01 is queued; scientific closeout is not yet terminal**  
Protocol: `h2-physical-transfer-v3-r5-confirmation`  
Branch: `main`

This is the closeout record for the new prospective H2-1 study. It is not a
rewrite of protocol v2. The original v2 primary endpoint remains `K=100,r=10`;
v2 found that endpoint support-limited at 25 and 50 shots. V3 uses the
prospectively registered v2 secondary endpoint, `K=100,r=5`, as the primary
endpoint of a new replication study with exactly 50 shots per independent H2-1
job.

## Frozen definition

| Item | Frozen value |
|---|---|
| Candidate | `generation_2_hybrid_angle_3` |
| Active space | 30 electrons / 20 spatial orbitals |
| Qubits and sector | 40; `N_alpha=N_beta=15` |
| Scientific HUGR SHA256 | `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b` |
| V3 endpoint | `K=100,r=5` |
| V3 shots/job | 50 |
| Measurement ordering | frequency, first-seen shot, alpha, beta |
| Fallback / Hamiltonian reranking | prohibited |
| Replication unit | independent Nexus job; no shot pooling |

## Historical and current physical evidence

The completed H2-1 v2 records are exploratory/discovery evidence. The v2
25-shot job returned 19 particle-valid shots, 5 anchor-novel determinants,
`G_Q=0.013259520835845251 E_h`, registered excess
`+0.011747205484923029 E_h`, and 12.47 HQC. The v2 50-shot job returned 34
particle-valid shots, 6 anchor-novel determinants,
`G_Q=0.005800340612978516 E_h`, registered excess
`+0.004288025262056294 E_h`, and 19.93 HQC. Both were support-short for the
historical `r=10` endpoint. H2-1 lifetime spend before v3 was 53.98 HQC.

The v3 primary job is:

| Experiment | Job | Status | Shots | Final result |
|---|---|---|---:|---|
| `h2_v3_r5_confirm_01` | `ff8d886e-17a0-432e-8862-833de8ea2214` | queued | 50 | pending recovery |

No confirm-02 or confirm-03 job has been submitted. The queued job is not a
negative result, support-shortfall, or scientific summary until the provider
returns a terminal result.

## Zero-HQC analyses and classical robustness

The zero-HQC package contains the unified valid-shot dataset, job-preserving
support overlap, normalized weighted Jaccard, recurrence, support-accumulation
curves, physical-prefix utility, leave-one-out and exact 32-subset Shapley
diagnostics, and HQC/shot efficiency. The post-frozen classical package
contains heat-bath-style and EN2 proposal diagnostics, deterministic search
budgets, a 2,000-draw random connected-set distribution, and an explicit
Dice/SHCI-unavailable record. These diagnostics do not replace the frozen
registered classical comparator.

## Required v3 summary

The final update will report, by independent v3 job, returned shots, particle
validity, anchor-novel support, `G_Q`, registered excess, post-frozen excess,
actual HQC, and classification. It will also report support-feasibility and
confirmatory-success fractions, mean/median/range where defined, determinant
utility anatomy, the optional-control decision, exact HQC accounting, pending
Helios status, and the strongest defensible claim. Support-shortfall jobs will
not be assigned an energy value.

## Separate Helios-1 stratum

Helios-1 job `9c5a8c9d-9c68-43fd-97ac-fe66a3edc13a` remains queued with no raw
result and no final cost. It is polled read-only, will not be retried
automatically, and is never pooled with H2-1 or Helios-1E evidence.

## Current conclusion

The completed evidence supports sparse, useful H2-1 anchor-novel determinant
support at the v2 `r=5` discovery budget, while the historical `r=10` endpoint
remains support-limited. V3 physical replication is pending and therefore
cannot yet establish reproducibility across independent confirmatory jobs.
No quantum-advantage, speedup, chemical-accuracy, generic selected-CI
superiority, or chemistry-design-causality claim is made.

Machine-readable protocol, ledger, figures, tables, and analysis artifacts are
under `results/budget_sqd_2fe2s/physical_h2/v3/`.

## Twenty-question reporting checklist

This interim matrix prevents the final report from silently omitting a
required question. `Pending` entries are intentionally not converted into
scientific values before v3 terminal recovery.

| # | Question | Interim answer |
|---:|---|---|
| 1 | Did emulator generation 2 reproduce? | Yes, five successful independent 100-shot Helios-1E jobs, with candidate-specific qualifications. |
| 2 | Did physical H2 produce anchor-novel support? | Yes; v2 25- and 50-shot jobs produced 5 and 6 anchor-novel determinants. |
| 3 | Was `r=5` discovery replicated prospectively? | Pending; confirm-01 is queued. |
| 4 | What fraction of confirmatory jobs supported `r=5`? | Pending terminal v3 job analysis. |
| 5 | What fraction had positive `G_Q`? | Pending terminal v3 job analysis. |
| 6 | What fraction beat the registered classical continuation? | Pending terminal v3 job analysis. |
| 7 | Did stronger post-frozen classical search change the conclusion? | It supplies stronger robustness context, including EN2; it does not replace the registered benchmark and prevents a generic classical-superiority claim. |
| 8 | Was physical utility dominated by one determinant? | Diagnostic Shapley anatomy is available: the largest absolute contribution accounts for 52.66% in v2-25 and 99.93% in v2-50; these are non-additive diagnostics. |
| 9 | Which excitation classes recur? | Excitation-rank, alpha/beta transition, and spin-sector recurrence are in `physical_emulator_recurrence.json`. |
| 10 | How much exact physical/emulator support overlaps? | For H2-25 versus H2-50, exact all-valid Jaccard is 0.1818, anchor-novel Jaccard is 0.10, and normalized weighted Jaccard is 0.5548; H2/emulator all-valid Jaccard ranges 0.0345–0.20 across pairs. |
| 11 | Why did `r=10` fail physically? | The two v2 jobs supplied only 5 and 6 unique anchor-novel determinants, creating support shortfall without fallback. |
| 12 | Does increasing shots necessarily increase utility? | No conclusion of monotonicity is justified; v2 support rose from 5 to 6 while `G_Q` decreased. |
| 13 | What was total physical HQC spend? | 53.98 finalized H2-1 HQC before v3; the final total awaits v3 terminal costing. |
| 14 | What was v3 incremental HQC spend? | 0 finalized HQC currently; the queued provider cost is provisional and excluded. |
| 15 | Did the near-zero control run? | No; the optional-control gate has not been met or authorized. |
| 16 | What did it show? | Not applicable; no near-zero physical result exists. |
| 17 | What is the pending Helios status? | Job `9c5a8c9d-9c68-43fd-97ac-fe66a3edc13a` remains queued with no result or final cost. |
| 18 | What is the strongest defensible claim? | Candidate-specific emulator reproducibility plus exploratory H2-1 sparse `r=5` utility; v3 physical replication is pending. |
| 19 | What remains unsupported? | Quantum advantage, speedup, chemical accuracy, generic selected-CI superiority, emulator-to-hardware prediction, and chemistry-design causality. |
| 20 | Is another physical experiment necessary? | Not before v3 recovery; no new experiment is currently authorized. |
