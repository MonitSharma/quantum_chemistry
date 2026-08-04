# Claim ledger

Outcome C: `REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION`

| Claim | Evidence | Status | Limitation |
|---|---|---|---|
| Generation-2 has reproducible fixed-budget quantum support/gain | fixed_budget_quantum_reanalysis.json, helios_1e_phase3_jobs.json, five successful 100-shot jobs | supported_with_qualification | Emulator-only; no physical claim |
| Generation-2 exceeds the strongest matched classical continuation at K=100,250,500,1000 for r=10 | candidate_fixed_budget_summary.json | supported_with_qualification | Candidate-specific; ablation replication incomplete |
| Previous fixed-(A99) gains | superseded_expanded_space_analysis.json | superseded_by_fixed_budget_reanalysis | Enlarged-space metric is diagnostic only |
| Chemistry-informed construction caused the result | circuit_ablation_local_results_v2.json, circuit_ablation_emulator_results_v2.json | unsupported | Several matched 100-shot ablation attempts were provider failures |
| Failed provider jobs are negative chemistry results | emulator_budget_ledger_phase3.json | unsupported | They are provider failures, not chemistry outcomes |
| Physical-device performance, exact FCI, chemical accuracy, or quantum advantage | PHYSICAL_HELIOS_REVIEW_PACKAGE.md | unsupported | Physical execution was prohibited |
