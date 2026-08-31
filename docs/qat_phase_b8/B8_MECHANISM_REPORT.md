# B8 mechanism report: 2Fe–2S productivity and lineage

## Scope

B8 is a frozen-artifact, classical-only mechanism analysis. It uses the B7 C4, C5, and G128 source/final determinant manifests and exact project Hamiltonian matrix elements. No provider calls, emulator jobs, or physical HQC executions were used.

## Findings

The main result is a basin-convergence result. C5 and G128 have only 57 shared determinants in their 500-determinant source sets (Jaccard 0.0604453871), but their frozen K10 spaces share 8,390 determinants. Their reconstructed coefficient orderings also agree strongly: the top-1000 coefficient supports intersect in 927 determinants (Jaccard 0.8639329). G128 K25 contains 9,933 of the C5 K10 determinants. This means the good C5/G128 outcome is not explained by literal source-set reuse; both sources discover a common productive descendant basin.

The top-productivity parent overlap is smaller but nonzero: the C5 and G128 source top-10/top-25/top-50/top-100 PT-like parent sets share 5, 14, 18, and 26 determinant identities respectively. Final candidate-score histories were not stored in the frozen recovery artifacts, so final-space PT-contribution overlap is not claimed; reconstructed final coefficients are used as the auditable structural proxy.

The source-to-external utility is heavy-tailed. For C5, the top 10 parents account for 51.9557% of non-HF PT-like external utility and the top 100 account for 84.7483%. C5 has 483/500 mixed-spin parents, and its non-HF mixed-spin parents have mean utility 0.000747978, versus 0.000232560 for non-mixed parents. Rank is informative but not sufficient: the non-HF rank/productivity Spearman correlation is -0.291875 (p=2.95e-11), while high-productivity rank-2 parents are prominent.

C4 is a distinct failure mode. Its source energy is lower than the C5 and G128 source energies, but its K10 energy is worse: -116.41294421006539 Eh versus -116.442601571925 Eh for C5 and -116.44030825255558 Eh for G128. C4's source has only 382/500 mixed-spin parents and its non-HF top-100 utility share is 68.6938%. Its final K10 space shares only 338 determinants with C5, and the top-100 coefficient supports have zero intersection. Thus a strong source variational energy is not a sufficient proxy for productive descendant access.

## B9 algorithm selection

The single primary B9 method is **C5 productivity-aware protected-parent MR-CIPSI**. It starts from the frozen C5 500-parent source. At every iteration it computes the multireference coupling numerator over the union of (a) the 1,000 largest-current-coefficient determinants and (b) 100 protected C5 source parents selected once, before the B9 K10 run, by the frozen B8 non-HF source-space PT-like productivity metric. External candidates are ranked by the existing deterministic EN_TOP_B score using that enlarged parent core, with the existing batch size and tie-breaking.

This is a single predeclared algorithm: the protected set is source-only, fixed before the B9 K10 execution, and is not selected using B9 outcomes or the C5 K10 final coefficients. The K10 gate is improvement over the closed C5 K10 baseline: below 10 mHa stops the primary method; 10–30 mHa permits one K25 extension; above 30 mHa authorizes K25. Residual acceptance remains below 1e-9.

## Evidence files

- `results/qat_phase_b8_2fe2s/B8_PRODUCTIVE_PARENTS.csv`
- `results/qat_phase_b8_2fe2s/B8_SOURCE_LINEAGE.csv`
- `results/qat_phase_b8_2fe2s/B8_C5_G128_COMPARISON.json`
- `results/qat_phase_b8_2fe2s/B8_FINAL_COEFFICIENT_COMPARISON.json`
- `results/qat_phase_b8_2fe2s/B8_C4_FAILURE_ANALYSIS.json`

All resource counters are zero: `provider_calls=0`, `emulator_hqc=0`, and `physical_hqc=0`.
