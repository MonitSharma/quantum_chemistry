# Claim ledger

Historical v2 outcome: `REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION`

Current v3 status: `V3_CONFIRMATION_FINAL_SLOT_PENDING_ANALYSIS`; confirm-01
and confirm-02 are terminally analyzed at 39.86 total v3 HQC. Both support r=5
and have positive GQ, but neither beats the registered classical continuation.
Confirm-03 is submitted as the final predeclared replication unit.

| Claim | Evidence | Status | Limitation |
|---|---|---|---|
| Generation-2 has reproducible fixed-budget quantum support/gain | fixed_budget_quantum_reanalysis.json, helios_1e_phase3_jobs.json, five successful 100-shot jobs | supported_with_qualification | Emulator-only; no physical claim |
| Generation-2 exceeds the strongest matched classical continuation at K=100,250,500,1000 for r=10 | candidate_fixed_budget_summary.json | supported_with_qualification | Candidate-specific; ablation replication incomplete |
| Previous fixed-(A99) gains | superseded_expanded_space_analysis.json | superseded_by_fixed_budget_reanalysis | Enlarged-space metric is diagnostic only |
| Chemistry-informed construction caused the result | circuit_ablation_local_results_v2.json, circuit_ablation_emulator_results_v2.json | unsupported | Several matched 100-shot ablation attempts were provider failures |
| Failed provider jobs are negative chemistry results | emulator_budget_ledger_phase3.json | unsupported | They are provider failures, not chemistry outcomes |
| Physical-device performance, exact FCI, chemical accuracy, or quantum advantage | PHYSICAL_HELIOS_REVIEW_PACKAGE.md | unsupported | Physical execution was prohibited |
| H2-1 v2 produces anchor-novel support at the new-study r=5 budget | physical_h2/v2/discovery/primary_25/analysis.json, physical_h2/v2/discovery/primary_50/analysis.json | supported_with_qualification | Exploratory v2 jobs; not prospective confirmation |
| V3 confirmatory H2-1 replication is complete | confirm-01/analysis.json; confirm-02/analysis.json; confirm-03/submission.json | pending | Two jobs are complete and confirm-03 is pending recovery; no fourth job is authorized |
| Post-frozen heat-bath-style/EN2 diagnostics strengthen classical robustness | physical_h2/v3/classical_robustness/classical_robustness.json | supported_as_robustness_only | Added after the registered comparator; not the original benchmark |
| V3 established chemistry-design causality | physical_h2/v3/protocol.json | unsupported_pending_data | V3 has no causal control by default; any optional near-zero control is diagnostic only |
