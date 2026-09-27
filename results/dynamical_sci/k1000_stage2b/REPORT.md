# Stage 2b: expanded-candidate dynamics at K_C=1000

Status: `EXPLORATORY_K1000_STAGE2B_EXPANDED_CANDIDATE_PANEL`. This is exploratory, not confirmatory. No quantum hardware or Phase-B/full-CAS oracle was used.

- Frozen core hash: `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`
- Hamiltonian SHA256: `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`
- Propagation support: 1000 frozen core + top 10000 Arm A candidates = 11000 determinants.
- Ordered basis hash: `70f759d05ee0deef55c0957f6b00e3fac4ca691eff4efdc082fe3dbbf0fb611b`
- Set basis hash: `123f69dbee05db0597aa533bb3b4002c203c31afea1da36bd66b347034d0bede`
- Projected H: 1,896,884 nonzeros.

## Frozen-grid outcomes

- C vs A positive cells: 0/48; C vs B positive: 43/48; C vs E positive: 5/48; union vs A positive: 0/48.

These counts summarize every requested time, packet size, and budget; no best-time selection is used. See `contrasts.csv` for the complete grid and values (mEh).

| B | t (a.u.) | packet | X_dyn C−A | X_coh C−B | X_phase C−E | X_union−A |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0.1 | 2 | -3.592389 | -0.003576 | -2.272691 | -0.638587 |
| 100 | 0.1 | 4 | -3.328048 | +0.260765 | -2.008350 | -0.673955 |
| 100 | 0.1 | 8 | -3.076120 | +0.512693 | -1.756422 | -0.546117 |
| 100 | 0.25 | 2 | -3.356983 | +0.226431 | -1.943293 | -0.627377 |
| 100 | 0.25 | 4 | -3.328048 | +0.255367 | -1.914357 | -0.501655 |
| 100 | 0.25 | 8 | -2.893722 | +0.689692 | -1.480031 | -0.546117 |
| 100 | 0.5 | 2 | -1.705359 | +0.088868 | -0.417539 | -0.425248 |
| 100 | 0.5 | 4 | -1.812996 | -0.018768 | -0.525176 | -0.218617 |
| 100 | 0.5 | 8 | -1.546275 | +0.247952 | -0.258455 | -0.336090 |
| 100 | 1 | 2 | -1.862664 | +0.172189 | -0.335013 | -0.242399 |
| 100 | 1 | 4 | -1.967518 | +0.067335 | -0.439866 | -0.083504 |
| 100 | 1 | 8 | -1.691771 | +0.343083 | -0.164119 | -0.251981 |
| 250 | 0.1 | 2 | -4.708456 | +0.161406 | -2.820578 | -1.123501 |
| 250 | 0.1 | 4 | -3.507569 | +1.362293 | -1.619691 | -0.853227 |
| 250 | 0.1 | 8 | -3.047757 | +1.822105 | -1.159880 | -0.961461 |
| 250 | 0.25 | 2 | -3.232179 | +0.106500 | -0.963071 | -1.074182 |
| 250 | 0.25 | 4 | -2.745436 | +0.593242 | -0.476329 | -0.839155 |
| 250 | 0.25 | 8 | -2.997405 | +0.341274 | -0.728298 | -0.948687 |
| 250 | 0.5 | 2 | -2.884005 | +0.056535 | -0.904827 | -0.903715 |
| 250 | 0.5 | 4 | -2.418562 | +0.521978 | -0.439385 | -0.806993 |
| 250 | 0.5 | 8 | -2.798544 | +0.141996 | -0.819366 | -0.544283 |
| 250 | 1 | 2 | -2.183272 | +0.013724 | -0.139906 | -0.699738 |
| 250 | 1 | 4 | -1.858817 | +0.338179 | +0.184549 | -0.394975 |
| 250 | 1 | 8 | -1.986745 | +0.210251 | +0.056621 | -0.466006 |
| 500 | 0.1 | 2 | -5.833862 | +0.166142 | -1.530044 | -3.052987 |
| 500 | 0.1 | 4 | -5.053615 | +0.946390 | -0.749796 | -2.788870 |
| 500 | 0.1 | 8 | -4.888241 | +1.111764 | -0.584422 | -2.440064 |
| 500 | 0.25 | 2 | -5.693638 | +0.154859 | -1.437742 | -3.046325 |
| 500 | 0.25 | 4 | -4.867366 | +0.981131 | -0.611470 | -2.607663 |
| 500 | 0.25 | 8 | -4.758032 | +1.090465 | -0.502136 | -2.255419 |
| 500 | 0.5 | 2 | -5.308101 | +0.096543 | -0.907589 | -2.995950 |
| 500 | 0.5 | 4 | -4.740412 | +0.664232 | -0.339901 | -2.429516 |
| 500 | 0.5 | 8 | -4.318101 | +1.086543 | +0.082411 | -2.180082 |
| 500 | 1 | 2 | -4.300903 | +0.156992 | -0.236133 | -2.223474 |
| 500 | 1 | 4 | -4.032645 | +0.425250 | +0.032126 | -2.215324 |
| 500 | 1 | 8 | -3.708552 | +0.749343 | +0.356219 | -2.128247 |
| 1000 | 0.1 | 2 | -6.931278 | -0.086920 | -3.406448 | -2.919213 |
| 1000 | 0.1 | 4 | -6.924107 | -0.079750 | -3.399278 | -2.857738 |
| 1000 | 0.1 | 8 | -6.017752 | +0.826606 | -2.492922 | -2.824666 |
| 1000 | 0.25 | 2 | -6.707583 | +0.087375 | -3.165867 | -2.840858 |
| 1000 | 0.25 | 4 | -6.675326 | +0.119632 | -3.133610 | -2.771883 |
| 1000 | 0.25 | 8 | -5.910368 | +0.884589 | -2.368652 | -2.729676 |
| 1000 | 0.5 | 2 | -6.231001 | -0.035509 | -2.715039 | -2.711971 |
| 1000 | 0.5 | 4 | -5.933843 | +0.261649 | -2.417881 | -2.662288 |
| 1000 | 0.5 | 8 | -4.980934 | +1.214558 | -1.464972 | -2.622355 |
| 1000 | 1 | 2 | -4.484048 | +0.105608 | -1.159642 | -2.481271 |
| 1000 | 1 | 4 | -4.418070 | +0.171586 | -1.093665 | -2.305767 |
| 1000 | 1 | 8 | -3.941119 | +0.648537 | -0.616714 | -1.989778 |

## Scientific interpretation

1. Coherent C beats residual+two-hop A at more than one time and packet size for budgets: `[]`.
2. Coherent C beats incoherent B repeatedly at budgets: `[100, 250, 500, 1000]`.
3. Coherent C beats phase-scrambled E repeatedly at budgets: `[500]`.
4. C-selected classical-tail ranks are in `a_rank_diagnostics.csv`; individual alpha/beta bitstrings and A-ranks are in `selected_determinants.csv`.
5. The 50/50 hybrid beats A in 0/48 cells. Hybrid provenance counts are in `hybrid_diagnostics.csv`.

An isolated positive cell is not evidence of a robust coherence mechanism. Tail promotion is meaningful only when accompanied by lower variational energy; complementarity is assessed separately by the fixed-budget A+C union.

## Direct answers and decision

1. **Does C beat residual+two-hop A? No.** It loses in all 48 matched cells. `X_dyn` ranges from −6.931 to −1.546 mEh.
2. **Does this occur at multiple times?** There is no positive C-vs-A result at any of the four separate times. The C-vs-B improvement appears broadly across the full time grid, but does not translate into beating A.
3. **Does the C-vs-B signal survive packet size?** Yes as a relative-to-B observation: C is lower in 43/48 cells (10/12 at B=100, 12/12 at B=250, 12/12 at B=500, and 9/12 at B=1000), spanning packet sizes 2, 4, and 8. This is not a win over A.
4. **Does C beat the phase-scrambled control? Rarely.** Only 5/48 cells are positive; `X_phase` ranges from −3.406 to +0.356 mEh. The maximum marginal probability standard error for E is 5.25×10⁻⁴, so these few positive cells are exploratory and weak.
5. **Does dynamics promote deeper A-ranked candidates?** Yes, in rank terms, but they were not more useful under the selected-space energy metric. Across the 12 C configurations per budget, median overlap with A top B is 33.5%, 32.0%, 39.0%, and 50.0% for B=100, 250, 500, and 1000. Thus C promotes many candidates outside A top B; median fractions ranked below A's top 1000 are 24.5%, 39.6%, 45.2%, and 50.1%, respectively. Despite this tail promotion, every matched C augmented energy is worse than A's.
6. **Does the 50/50 A+C union help? No.** It beats A in 0/48 cells; `X_union` ranges from −3.053 to −0.084 mEh. Across the 48 final hybrid supports, median membership counts are A-only 84.5, C-only 162.5, shared 117.5, and neither top-B list 0.0. `added_by` records construction order; `source_category` distinguishes top-B membership.
7. **Should we scale this result to K_C=10000? No-go on the current evidence.** The signal against the incoherent control is interesting, but coherent C never beats the strongest classical arm, the hybrid adds no fixed-budget value, and the apparent C-vs-E positives are sparse. Do not infer a coherence mechanism or quantum advantage from this panel.

**Signal classification:** repeated C-vs-B difference; isolated C-vs-E positives; clear A-rank tail promotion without energy utility against A; null C-vs-A and hybrid comparisons. The propagation universe remains restricted to candidates generated by Arm A top 10000, so this cannot establish discovery outside that universe.

## Scope limitation

The propagation universe is constructed from the top L candidates generated by Arm A. The experiment tests whether dynamics can promote useful candidates from deeper within this broad classical-generated pool. It cannot establish discovery outside the classical-generated universe, and it is not full-CAS propagation.

## Runtime and reproducibility

Total wall time: 1568.6 s; peak RSS: 1.096 GB. Arm A candidate generation: 135.2 s; projected-H build: 499.9 s; matrix nnz: 1,896,884.

The protocol, environment, file hashes, and checkpoints are recorded in `protocol.json`, `summary.json`, `resource_summary.json`, and `probabilities/`. The runner resumes from cached Arm A, sparse-H, probability, and energy checkpoints. No Stage 2b results are overwritten on purpose.

## Provenance and execution

- Server: `LHC-104-070`; branch/commit at run: `2fe2s` / `f80fa0868946591ef06f3af01e53ea26ca40ec6f`.
- Exact detached command (run from the repository root): `cd /home/hclau/quantum_chemistry && nohup env MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 .venv/bin/python -u scripts/dynamical_sci/run_k1000_stage2b.py > results/dynamical_sci/k1000_stage2b/nohup.log 2>&1 < /dev/null & echo $! > results/dynamical_sci/k1000_stage2b/job.pid`
- Inputs, proposer, runner, and helper SHA-256 values are recorded in `summary.json`, along with the frozen basis hashes above.
- Thread limits: `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`.
- PID file: `job.pid`; nohup log: `nohup.log`.

