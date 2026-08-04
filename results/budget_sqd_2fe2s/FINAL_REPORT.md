# BUDGET-SQD [2Fe–2S] final report

## Outcome

`REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION`

The corrected fixed-budget analysis uses exact K-dimensional joint determinant subspaces, no fallback, and quantum support ordered by observed frequency, first-seen shot index, alpha integer, and beta integer. Generation-2 has 5 successful independent 100-shot jobs and 5 positive fixed-budget gains at K=100/r=10. Its mean excess gain over the strongest matched classical continuation is 0.0074184067 Eh, with bootstrap interval [0.0035904245, 0.010838724] Eh.

The result is candidate-specific emulator evidence. Local ablations were completed, but provider replication was incomplete: several 100-shot ablation attempts returned `Selene error: Unexpected end of stream`; successful shuffled-angle and random-tree controls do not establish uniform chemistry-design attribution. No physical jobs were submitted.

Phase-three ledger totals and all raw/HUGR/sample hashes are in emulator_budget_ledger_phase3.json; predicted spend remains below the 1,250-HQC cap. The former fixed-A99 enlarged-space metric is retained only as superseded diagnostic evidence.

Limitations: Dice/SHCI is unavailable; the canonical CCSD diagnostic did not converge; direct block2 MPS sampling is not exposed; mutual-information source data are absent; physical approval is absent; the original external FCIDUMP source was not present; artifacts are generated deterministically from the frozen NPZ; this is not exact FCI; no chemical-accuracy or quantum-advantage claim is made.

No physical Helios job was submitted. The hardened historical execution path refuses `--execute`.
