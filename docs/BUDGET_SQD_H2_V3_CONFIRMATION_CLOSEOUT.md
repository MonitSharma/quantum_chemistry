# BUDGET-SQD H2-1 v3 confirmation closeout

Status: **final v3 closeout — mixed classical excess; no further primary job authorized**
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

The v3 primary jobs are:

| Experiment | Job | Status | Shots | Final result |
|---|---|---|---:|---|
| `h2_v3_r5_confirm_01` | `ff8d886e-17a0-432e-8862-833de8ea2214` | completed | 50 | 33 valid; 9 anchor-novel r=5; `G_Q=0.000001555531397912091 E_h`; registered excess `-0.00151075981952431 E_h`; 19.93 HQC; `REGISTERED_CLASSICAL_STRONGER` |
| `h2_v3_r5_confirm_02` | `374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2` | completed | 50 | 35 valid; 7 anchor-novel r=5; `G_Q=0.00007658183236003424 E_h`; registered excess `-0.0014357335185621878 E_h`; 19.93 HQC; `REGISTERED_CLASSICAL_STRONGER` |
| `h2_v3_r5_confirm_03` | `33844313-1560-463d-bb51-5d2730aca448` | completed | 50 | 39 valid; 8 anchor-novel r=5; `G_Q=0.010220492449221297 E_h`; registered excess `+0.008708177098299075 E_h`; 19.93 HQC; `CONFIRMATORY_SUCCESS` |

All three predeclared v3 jobs are terminally analyzed. They are all
support-feasible and have positive fixed-budget utility; one of three beats
the registered classical continuation. The final outcome is
`R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`. No fourth primary job is
authorized.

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

The final report records, by independent v3 job, returned shots, particle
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
remains support-limited. Three prospective 50-shot H2-1 jobs independently
produced support-feasible positive utility; one exceeded the registered
classical continuation and two did not. This supports a mixed physical utility
result, not a uniform physical-superiority claim. No fourth primary job is
authorized, and the optional near-zero control was not authorized because only
one of three jobs beat the registered comparator.
No quantum-advantage, speedup, chemical-accuracy, generic selected-CI
superiority, or chemistry-design-causality claim is made.

Machine-readable protocol, ledger, figures, tables, and analysis artifacts are
under `results/budget_sqd_2fe2s/physical_h2/v3/`.

## Twenty-question reporting checklist

This final matrix records every required question without pooling independent
jobs or treating provider-pending Helios evidence as part of H2-1.

| # | Question | Interim answer |
|---:|---|---|
| 1 | Did emulator generation 2 reproduce? | Yes, five successful independent 100-shot Helios-1E jobs, with candidate-specific qualifications. |
| 2 | Did physical H2 produce anchor-novel support? | Yes; v2 25- and 50-shot jobs produced 5 and 6 anchor-novel determinants. |
| 3 | Was `r=5` discovery replicated prospectively? | Yes; three independent v3 jobs completed. |
| 4 | What fraction of confirmatory jobs supported `r=5`? | 3/3 completed v3 jobs (100%). |
| 5 | What fraction had positive `G_Q`? | 3/3 completed v3 jobs (100%). |
| 6 | What fraction beat the registered classical continuation? | 1/3 completed v3 jobs (33.3%). |
| 7 | Did stronger post-frozen classical search change the conclusion? | It supplies stronger robustness context, including EN2; it does not replace the registered benchmark and prevents a generic classical-superiority claim. |
| 8 | Was physical utility dominated by one determinant? | Diagnostic Shapley anatomy is available: the largest absolute contribution accounts for 52.66% in v2-25 and 99.93% in v2-50; these are non-additive diagnostics. |
| 9 | Which excitation classes recur? | Excitation-rank, alpha/beta transition, and spin-sector recurrence are in `physical_emulator_recurrence.json`. |
| 10 | How much exact physical/emulator support overlaps? | For H2-25 versus H2-50, exact all-valid Jaccard is 0.1818, anchor-novel Jaccard is 0.10, and normalized weighted Jaccard is 0.5548; H2/emulator all-valid Jaccard ranges 0.0345–0.20 across pairs. |
| 11 | Why did `r=10` fail physically? | The two v2 jobs supplied only 5 and 6 unique anchor-novel determinants, creating support shortfall without fallback. |
| 12 | Does increasing shots necessarily increase utility? | No conclusion of monotonicity is justified; v2 support rose from 5 to 6 while `G_Q` decreased. |
| 13 | What was total physical HQC spend? | 113.77 finalized H2-1 HQC: 53.98 v2 plus 59.79 for v3 confirm-01/02/03. |
| 14 | What was v3 incremental HQC spend? | 59.79 finalized HQC; no further primary job is authorized. |
| 15 | Did the near-zero control run? | No; only 1/3 v3 jobs beat the registered comparator, so the optional diagnostic was not justified under the HQC-conservation gate. |
| 16 | What did it show? | Not applicable; no near-zero physical result exists. |
| 17 | What is the pending Helios status? | Job `9c5a8c9d-9c68-43fd-97ac-fe66a3edc13a` remains queued with no result or final cost. |
| 18 | What is the strongest defensible claim? | Candidate-specific emulator reproducibility plus three prospective H2-1 observations with support-feasible positive `r=5` utility; one of three beat the registered continuation. |
| 19 | What remains unsupported? | Quantum advantage, speedup, chemical accuracy, generic selected-CI superiority, emulator-to-hardware prediction, and chemistry-design causality. |
| 20 | Is another physical experiment necessary? | No additional BUDGET-SQD primary or optional-control job is scientifically justified under this protocol; close v3. |
