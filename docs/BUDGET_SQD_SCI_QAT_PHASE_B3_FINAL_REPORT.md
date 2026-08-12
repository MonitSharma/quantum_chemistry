# BUDGET-SQD SCI QAT Phase B.3 Final Report

Date: 2026-08-12
Classification: `B3_CLASSICAL_BACKEND_BLOCKED`

Required sub-classifications:

- Production backend: `B3_PRODUCTION_BACKEND_FAILED`
- Quantum seed: `B3_QUANTUM_SEED_EARLY_EFFECT_ONLY`
- Ranking/support diagnosis: `UNRESOLVED`
- Hardware decision: `NO_FURTHER_2FE2S_QPU_RECOMMENDED`

All work was local-only. New physical execution: **NO**. New emulator jobs: 0.
The frozen K=500/750/1000 diagnostic, Dice attempt, internal dynamic solver,
historical emulator inventory, tables, figures, and validator are under
`results/qat_phase_b3_2fe2s/`.

## Executive result

The required frozen-tail signal is real as a static diagnostic: 3/5 physical
jobs remain more than 2 mHa ahead of pure ASCI at K=500, K=750, and K=1000.
That signal does not establish a dynamic SCI advantage. The internal solver is
iterative, coefficient-dependent, and sparse in selected-space connectivity,
but its best strict all-selected endpoint is only `-116.353148705 Eh` at K=250,
252.276 mHa above the preserved Tracker HCI endpoint `-116.605425 Eh`.
The best strict physical-seeded HCI endpoint is `-116.337899875 Eh`, also far outside the
Bronze gate. Dice/SHCI could not build on this ARM64 macOS host because the
upstream build requires unsupported `-fopenmp` under Apple Clang, in addition
to missing Boost/Linux dependencies.

## Explicit answers

1. **Dice/SHCI attempted?** Yes. The official repository was cloned in an isolated temporary checkout and `make Dice -j2` was attempted.
2. **Did it build?** No; Apple Clang rejected `-fopenmp`.
3. **Did it run 2Fe–2S?** No executable was produced.
4. **Best Dice variational energy?** None; backend unavailable.
5. **Could Dice accept external seeds?** Not tested because it did not build; no repository adapter exists here for proposal extraction.
6. **If not, what internal backend?** `chemistry/budget_sqd/dynamic_sci.py`, an explicit-joint sparse selected-CI engine.
7. **Truly iterative selected CI?** Yes. It diagonalizes the current space, generates connected external determinants, scores them, and adds a deterministic batch repeatedly.
8. **Coefficient-dependent candidates?** Yes. HCI uses current coefficient-weighted couplings; EN and ASCI-style modes use the current energy denominator and accumulated numerator.
9. **All-pairs K² scanning avoided?** Yes in the B3 path. Connected excitations are generated from each selected determinant and looked up in an index; the legacy B2 all-pairs routine is not used.
10. **Scale reached?** Dynamic K=250 for nine bounded runs; the sparse scaling probe reached actual K=2000 before support shortfall, and static frozen-tail validation reached K=1000 with residuals below `4e-13`.

11. **Best pure-classical variational energy?** `-116.353148705 Eh` (strict EN_TOP_B, HF start, K=250).
12. **Error to HCI?** 252.276 mHa.
13. **Error to HI-VQE?** 251.533 mHa (`-116.6046821 Eh` reference).
14. **Largest determinant space?** 2000 in the sparse scaling probe; 1000 for the static diagnostic and 250 for the strict dynamic benchmark.
15. **Candidate evaluations?** The strict all-selected K=250 pure-HF HCI run generated `3,976,875` raw connected neighbor visits; `322,875` was the earlier coefficient-core coupling-evaluation count and is not substituted for the raw count. The strict records distinguish raw connected visits, unique external candidates, and scored candidates.
16. **SCI iterations?** Five completed selection iterations for each K=250 benchmark; the scaling probe stopped at actual K=2000 with `support_shortfall`.
17. **Memory?** The strict all-selected K=250 benchmark recorded a maximum process RSS of approximately 693 MiB; the sparse scaling probe alone recorded approximately 127 MiB at its largest actual K=2000.
18. **Wall time?** Strict K=250 endpoints took about 171–197 s per run on this host; the scaling probe took 6.3 s at K=500, 13.0 s at K=1000, and 27.9 s at actual K=2000.
19. **Backend tier?** Failed: the best pure-classical endpoint is >100 mHa from HCI.

20. **Did the 3/5 K=250 static signal persist at K=500?** Yes: 3/5 jobs exceeded 2 mHa.
21. **At K=750?** Yes: 3/5 exceeded 2 mHa.
22. **At K=1000?** Yes: 3/5 exceeded 2 mHa.
23. **Exact margins (mHa, pure ASCI minus seeded; positive means seeded is lower):**

| Job | K=500 | K=750 | K=1000 |
|---|---:|---:|---:|
| H2_v2_25 | 15.385 | 15.263 | 15.390 |
| H2_v2_50 | 5.660 | 5.626 | 5.623 |
| H2_v3_confirm_01 | -0.190 | -0.029 | -0.027 |
| H2_v3_confirm_02 | -0.146 | 0.013 | 0.021 |
| H2_v3_confirm_03 | 11.187 | 11.081 | 11.082 |

24. **Do physical seeds help when inserted at the start?** In matched HCI K=250 runs, 3/5 had lower energy than pure HF; this is a static bounded signal, not a convergence claim.
25. **Do they help injected at K=100?** Yes for 3/5 matched cases: H2_v2_25, H2_v2_50, and H2_v3_confirm_03 are lower than the classical-style additions by 13.224, 4.194, and 9.814 mHa respectively. This is a matched-cardinality static endpoint, not a production convergence claim.
26. **At K=250?** Yes for the same 3/5 cases, by 15.398, 5.894, and 11.316 mHa respectively. No K=1000 injection is authorized because the scaling probe stops at actual K=2000 with support shortfall.
27. **At K=1000?** Not run dynamically; K=1000 remains static frozen-tail only.
28. **Jobs improving matched-K energy?** 3/5 at both K=100 and K=250: H2_v2_25, H2_v2_50, and H2_v3_confirm_03.
29. **Jobs reducing determinant count to target?** Not applicable at matched endpoints: every case is explicitly constructed at the target cardinality.
30. **Jobs reducing candidate evaluations?** The strict table reports raw connected visits, coupling evaluations, unique external candidates, and retained candidates for every matched run; the K=100/K=250 injection endpoint comparison is not a claim of lower-cost production convergence.
31. **Jobs reducing SCI iterations?** The strict table records exact iteration counts and termination status for every matched run; matched K=100/K=250 injections terminate at the target cardinality by construction.
32. **Jobs reducing wall time?** The strict table records wall time for every matched run; no advantage claim is made without the complete resource comparison.

33. **Important physical determinants in the converged state?** The strict matched runs persist explicit determinant identities and coefficients; table 6 gives the separate classical rediscovery trace.
34. **Their coefficients?** They are recorded in the strict result JSONs and are not treated as a quantum-advantage claim.
35. **When discovered classically?** The EN rediscovery trace records first-generation candidate counts where a measured determinant is found; missing entries remain missing rather than being imputed.
36. **Candidate budget needed?** At least the tested 500-determinant EN space was insufficient; a converged requirement cannot be inferred.
37. **Unusually hard for classical SCI?** Not established. The static support advantage is compatible with frozen support/ranking effects.
38. **Utility only in larger correlated spaces?** Not established.

39. **Does measurement ranking work?** It supplies a reproducible static K=500–1000 support signal, but dynamic utility is not established.
40. **Does oracle ranking work?** Historical classical oracle proposals were used as controls; no complete oracle-vs-measurement dynamic study was justified.
41. **Bottleneck: support or ranking?** The evidence points to both being unresolved; the immediate engineering bottleneck is dynamic candidate-generation cost and backend accuracy.
42. **QPU configurations absent from strong early classical rankings?** Not certified; no persisted determinant-level rediscovery comparison was run.

43. **Existing emulator jobs reanalyzed?** 22 completed NPZ arrays are inventory- and hash-verified across the historical pilot, Phase 2, and Phase 3 strata. Five generation-2 100-shot streams were rerun under strict B3 settings; the remaining 17 are explicitly inventory-only after the local resource cap.
44. **Same production-SCI behavior?** No pooled conclusion; historical emulator data are provenance-separated and are not used to claim H2 production-SCI performance.
45. **New emulator scientifically necessary?** No. Existing data and the Failed classical gate left no unresolved emulator question.
46. **If yes, exact question?** Not applicable.
47. **New emulator HQC spent?** 0.
48. **New emulator jobs?** 0.
49. **Full 40q compatibility verified?** Historical artifacts are hash-verified; no new 40q submission or compatibility execution was performed.
50. **Did emulator evidence alter future physical protocol?** No; the future physical protocol remains unapproved because the classical gate failed.

51. **Any new B3 method reach -116.60 Eh?** No; this is restricted to the new B3 calculations. The preserved historical Tracker endpoints remain separate evidence.
52. **Reach HI-VQE?** No, in the new B3 calculations.
53. **Beat HI-VQE?** No, in the new B3 calculations.
54. **Reach HCI?** No, in the new B3 calculations.
55. **Best certified variational energy?** The strict all-selected B3 endpoint is `-116.353148705 Eh` (pure-HF EN_TOP_B at K=250); the best strict physical-seeded endpoint is `-116.337899875 Eh`. Neither is a Tracker-level result. The preserved historical Tracker HCI remains `-116.605425 Eh`.

56. **Quantum-seed convergence effect?** A static frozen-tail effect is observed; a dynamic quantum-seed convergence effect is not established.
57. **Reproducible across physical jobs?** The static effect is present in 3/5 jobs at all three checkpoints, but not enough to establish matched-resource quantum value.
58. **Determinant-discovery advantage candidate?** No defensible candidate after the Failed backend gate.
59. **Tracker-record candidate?** No.
60. **Evidence for prospective physical confirmation?** No; no new physical run is justified.

61. **Another 2Fe–2S physical run recommended?** No.
62. **Which device?** None.
63. **How many shots?** None.
64. **Predicted HQC?** `N/A`; no future physical target was authorized. New B3 physical HQC is `0`.
65. **Exact HUGR hash?** Not applicable; no future physical protocol was authorized or compiled for submission.
66. **Future protocol frozen?** The B3 local-only protocol is frozen; no prospective physical protocol is authorized.
67. **Was a physical execute job submitted?** **NO**.

68. **Continue 2Fe–2S physical validation tomorrow?** No.
69. **Close 2Fe–2S and move to N2?** Yes, after preserving this engineering-resolution record.
70. **Abandon BUDGET-SQD-SCI?** Abandon it as a claimed advantage programme on this evidence; retain the code and artifacts as a reproducible negative/blocked audit.
71. **Exact next action?** Move to the N2 programme; if a future 2Fe–2S revisit is desired, first use a Linux x86_64/WSL/HPC environment to build Dice with GNU/Intel OpenMP, Boost, MPI, Eigen, and HDF5, then rerun only after a real Gold/Silver backend exists.

## Claim ledger and artifacts

The tables and figures required by the protocol are in
`results/qat_phase_b3_2fe2s/tables/` and `results/qat_phase_b3_2fe2s/figures/`.
The Dice evidence is in `results/qat_phase_b3_2fe2s/dice/`; reusable emulator
inventory is in `results/qat_phase_b3_2fe2s/emulator_existing/`.

Machine-readable decision and budget records are
`results/qat_phase_b3_2fe2s/b3_decision_record.json`,
`results/qat_phase_b3_2fe2s/emulator_budget_ledger.json`, and
`results/qat_phase_b3_2fe2s/resource_accounting.json`. No quantum advantage
claim is made. Resource categories remain separate: historical physical H2
data, historical emulator data, new B3 emulator HQC `0`, and new B3 physical
HQC `0`.
