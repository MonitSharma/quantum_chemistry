# Overnight scientific report

Status: **COMPLETE_WITH_GATES_RECORDED**

1. **Start HEAD.** `545c7758a866c66fbac2d79914dfa41b5f3398b0`.

2. **Final HEAD.** `19f2b8b6ccc38d1c92918dfd47fd1dcb665406ef` on `development`; local, GitHub, HPC development, and HPC execution mirrors were synchronized by fast-forward. `main` and `autosqd` were not changed.

3. **Execution SHAs.** Frozen historical reproductions retain their recorded upstream/provenance commits; the strict/overnight scientific runs used `19f2b8b6ccc38d1c92918dfd47fd1dcb665406ef`, and the HPC test audit used `31837f78744f24a6574218723ec1ee345452e77b`. The N2 3.00 run used upstream `438dafd51c1680a67cdcf85f2dd96497e004540a`.

4. **Corrections.** Corrected AFQMC status to not integrated, corrected ML interpretation, labelled the 4Fe protocol deviation, and separated retrospective K10-tail evidence from prospective residual generation.

5. **Strict 4Fe energy/residual.** `-327.0427023211641 Eh`, residual `5.033e-13`; certificate PASS, frozen basis/input retained.

6. **Strict 2Fe energy/residual.** `-116.43163051966366 Eh`, residual `7.332e-14`; certificate PASS.

7. **Strict N2 energies/residuals.** N2 1.10: `-108.92377831409783 Eh`, `6.893e-14`; N2 2.00: `-108.91727800520293 Eh`, `9.952e-14`; N2 3.00: `-108.7966409586684 Eh`, `8.571e-14`. All strict certificates PASS the `1e-8` target.

8. **4Fe comparability.** The full-COO result is numerically valid, but external QAT comparability remains unresolved because method/scale conventions are not certified equivalent. It is not presented as an externally validated accuracy claim.

9. **2Fe failure mechanism.** The generic schedule encountered a large, inefficient external pool/trim path and did not recover the historical target; the failure is computational/proposer quality, not evidence that strict diagonalization is invalid.

10. **Diagnostic K10 variants.** Seed 7, effort 0.4: `-116.44337566441314 Eh` strict; seed 42, effort 1.0: `-116.43183599078287 Eh` strict. Both are valid diagnostics; seed 7 is best observed.

11. **Best 2Fe.** The seed-7 effort-0.4 diagnostic is the best observed bounded result, but it remains well above the external reference context.

12. **K50 HOLD.** No full-COO K50 promotion is authorized. The compact-core study informs design only; K50 remains HOLD.

13. **Prospective RA-BSQD.** Core-only candidate generation produced 436,031 candidates without reading the known K10 tail; multireference EN/PT2 gains at B=100/250/500/1000 were 26.155/35.121/41.917/48.960 mHa. Gate PASS.

14. **Retrospective versus prospective.** The older K10-tail proposal is retained only as a retrospective residual upper bound; the reported RA-BSQD gate is based on the independent core-only prospective pool.

15. **Best proposer by budget.** At B=100/250/500/1000 the best recorded classical proposer is multireference EN/PT2 in each case. The linear occupation-transfer model improves over random at B=250/500 but loses coefficient control and is rejected as final proposer.

16. **Core-size study.** K50/K100/K250 projected energies are `-116.32786558217525`, `-116.36171200435201`, `-116.38645169386206 Eh`; coefficient masses are 0.790684/0.850709/0.915513. K100 is the working cost/coverage compromise.

17. **Actual circuit architecture.** The offline circuit is a 40-qubit number-preserving Givens/Jastrow residual circuit with 24 logical two-qubit interactions.

18. **State preparation.** It uses classical-mixture preparation sampled from the frozen core coefficient probabilities; this is an explicit offline model, not a provider execution.

19. **Ideal circuit sampling.** Internal sparse ideal shot sampling completed at B=100/250/500/1000 with 28/47/64/85 unique novel candidates, respectively.

20. **Ideal quantum DeltaE(B).** Circuit-derived incremental gains were 0.058861/0.049984/0.058976/0.059988 mHa at B=100/250/500/1000.

21. **Matched classical DeltaE(B).** The matched multireference EN/PT2 gains were 26.155/35.121/41.917/48.960 mHa; the ideal circuit does not provide competitive incremental utility.

22. **Provider preflight.** Not justified: provider preflight is `NO_GO` because the offline circuit fails the matched-budget utility gate. No provider, emulator, QPU, or HQC call was made.

23. **N2 3.00 result.** The K1k run reported `-108.79663834649212 Eh` and PT2 `-108.92006062844473 Eh`; strict re-diagonalization gives `-108.7966409586684 Eh` with residual `8.571e-14`. FCIDUMP SHA-256 is `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e`; phase-0 wall time was 4562.61 s.

24. **AFQMC.** `ipie 0.7.1` was installed in an isolated environment, but no production AFQMC run was launched; status is `AFQMC_NOT_YET_INTEGRATED`.

25. **Test audit.** The targeted current-path audit produced 21 passes and 8 optional correlated-sampler environment failures due absent Qiskit/CUDA-Q. The classification is recorded in `results/overnight/HPC_TEST_AUDIT.json`; frozen scientific semantics were not changed.

26. **Resource usage.** The N2 3.00 run used the detached HPC process with 18 OpenMP threads and approximately 4562.61 s phase-0 wall time; disk remained ample. Its watcher completed strict certification and archival.

27. **Provider/HQC ledger.** Provider calls: 0; emulator/HQC calls: 0; physical HQC calls: 0.

28. **Negative results.** Generic 2Fe quality recovery, K50 promotion, linear occupation-transfer final proposer, and ideal quantum utility gates all failed or remained insufficient; these are recorded as negative evidence rather than omitted.

29. **Current NO-GO paths.** No provider/QPU/emulator/HQC execution; no K50 full-COO promotion; no AFQMC production claim; no external 4Fe comparability claim; no claim that the offline circuit beats the classical proposer.

30. **Exact next-morning decision.** Use K100 plus prospective multireference EN/PT2 as the current classical path; keep provider preflight and K50 on HOLD/NO-GO; resolve the 4Fe external protocol convention and prepare a real provider-compatible circuit/state-preparation implementation only after a new offline matched-budget utility gate passes.

## Archive and provenance

Full overnight results were archived on HPC at
`/home/hclau/quantum_chem/archives/overnight_completed_20260826/budget_sqd_overnight_20260826_202300.tar.gz`.
The SHA-256 is
`ce5844dc3706dd6692e6acd9e5bde9bcf607af3c9be5cf0545042527eaf53ffc`.
`tar -tzf` readback passed. No HPC result directories were deleted.
