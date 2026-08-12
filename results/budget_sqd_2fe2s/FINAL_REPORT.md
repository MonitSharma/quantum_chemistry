# BUDGET-SQD [2Fe–2S] final report

## Historical v2 outcome

`REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION`

The corrected fixed-budget analysis uses exact K-dimensional joint determinant subspaces, no fallback, and quantum support ordered by observed frequency, first-seen shot index, alpha integer, and beta integer. Generation-2 has 5 successful independent 100-shot jobs and 5 positive fixed-budget gains at K=100/r=10. Its mean excess gain over the strongest matched classical continuation is 0.0074184067 Eh, with bootstrap interval [0.0035904245, 0.010838724] Eh.

The result is candidate-specific emulator evidence. Local ablations were completed, but provider replication was incomplete: several 100-shot ablation attempts returned `Selene error: Unexpected end of stream`; successful shuffled-angle and random-tree controls do not establish uniform chemistry-design attribution. The historical v2 campaign submitted no physical job; the separate prospective v3 H2-1 campaign is tracked below.

Phase-three ledger totals and all raw/HUGR/sample hashes are in emulator_budget_ledger_phase3.json; predicted spend remains below the 1,250-HQC cap. The former fixed-A99 enlarged-space metric is retained only as superseded diagnostic evidence.

Limitations: Dice/SHCI is unavailable; the canonical CCSD diagnostic did not converge; direct block2 MPS sampling is not exposed; mutual-information source data are absent; the original external FCIDUMP source was not present; artifacts are generated deterministically from the frozen NPZ; this is not exact FCI; no chemical-accuracy or quantum-advantage claim is made. These limitations describe the historical v2 closeout.

The v2 discovery campaign did not submit a 100-shot rescue job. A separate
prospective v3 campaign is now in progress and must not be conflated with this
historical report.

## V3 final status

Protocol `h2-physical-transfer-v3-r5-confirmation` was committed before
execution. It fixes the new-study endpoint at `K=100,r=5`, exactly 50 shots per
independent H2-1 job, at most three primary jobs, and a 70-HQC primary cap.
Fresh H2-1SC costing returned 21 HQC at 95% confidence for the frozen primary
and 21 HQC for the optional matched-depth near-zero circuit; cost-only planning
charged 0 HQC.

The first corrected submission, `ff8d886e-17a0-432e-8862-833de8ea2214`, is
terminally analyzed. It returned 50/50 shots, 33/50 particle-sector-valid
shots, 9 anchor-novel determinants at r=5, and final cost 19.93 HQC. The
fixed-budget gain was positive (`1.555531397912091e-6 Eh`), but the registered
classical excess was negative (`-0.00151075981952431 Eh`), so its classification
is `REGISTERED_CLASSICAL_STRONGER`. This is not a provider failure and is not
retried. Confirm-02 (`374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2`) then completed at
19.93 HQC with 35/50 particle-sector-valid shots, 7 anchor-novel determinants,
positive fixed-budget gain (`0.00007658183236003424 Eh`), and negative
registered excess (`-0.0014357335185621878 Eh`). It is classified
`REGISTERED_CLASSICAL_STRONGER`, is not retried. Confirm-03
(`33844313-1560-463d-bb51-5d2730aca448`) is submitted as the final predeclared
primary slot; it completed at 19.93 HQC with 39/50 particle-sector-valid
shots, 8 anchor-novel determinants, positive fixed-budget gain
(`0.010220492449221297 Eh`), and positive registered excess
(`0.008708177098299075 Eh`). Its classification is `CONFIRMATORY_SUCCESS`.

Across the three independent v3 jobs, support feasibility is 3/3, positive
fixed-budget utility is 3/3, and registered-classical wins are 1/3. Final v3
spend is 59.79 HQC; total H2-1 spend is 113.77 HQC. The final outcome is
`R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`. The optional near-zero
control was not authorized because one of three jobs beat the registered
comparator; no fourth primary job is authorized.

Zero-HQC v3 analyses are under
`physical_h2/v3/zero_hqc_analysis/`, post-frozen classical robustness under
`physical_h2/v3/classical_robustness/`, and publication figures under
`physical_h2/v3/figures/`.
