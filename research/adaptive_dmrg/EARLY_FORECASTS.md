# What can we predict before M=4000?

**A forecast can improve average accuracy while making an unsafe stopping decision.** By M=3000 the Gaussian process (GP) improves the 5 µEh Brier score from 0.281 to 0.146 against the training-frequency baseline. Its probability of meeting 50 µEh at 1.50 Å is 0.995. The actual gap is 151.585 µEh. The same error recurs at all four observation times because the same difficult geometry is held out. This is one failure mechanism observed repeatedly.

![Held-out forecasts and upper predictions at M=3000](figures/forecast.png)

## What was observed and when

The [offline forecasting code](../../scripts/adaptive_dmrg/forecast.py) uses the first October D₂h NO optimization at each distance. Freeze a decision after the last sweep of each stage M=500, 1000, 2000 and 3000. The [36 input rows](../../results/adaptive_dmrg/prefix_inputs.csv) contain only five model features. They are the final two-site discarded weight, energy drop since the preceding cap, absolute change in the last sweep, stage wall seconds and running peak RSS. Bond length is the grouping key. M chooses the model. Neither enters the regression. The feature extractor takes no reference energy or later replay. Prefix tests physically remove later stages and sweeps.

Within each cap, each fold trains on eight geometries. Every descendant including the refined 1.50 Å run stays with its parent. All estimates use the same development campaign. Changing the held-out replay label leaves its own predictions unchanged. No molecular, solver or hardware transfer has been measured.

The [labels](../../results/adaptive_dmrg/prefix_labels.csv) are deliberately separate.

| Target | Definition and limitation |
|---|---|
| Sweep gap | Current optimizer energy minus the November replay, in µEh. This is a mixed observable. A normalized same-prefix checkpoint is missing. |
| Replay gap | First October M=4000 normalized replay minus November replay, in µEh. The event for a tolerance is that this gap is within tolerance. All nine differences are positive. The three failed short-bond transformations remain descriptive stress tests and cannot trigger stops. |
| First cap | First recorded eligible cap along the B7 path at 5 µEh. Outputs are continuous proxies for an observed discrete cap, never an estimate of a proven minimum M. Refinement changes basis. |
| Remaining time | Timed subsequent October ladder, polish and worker replay plus complete later jobs needed for that B7 path and the fixed audit charge. Missing October wrapper overhead cannot be split at the decision point. This is a partial time target. |
| Peak RSS | Highest recorded worker RSS on that same 5 µEh path, including the prefix. These resource targets depend on retrospective eligibility and host conditions. |

## Reproducible small-model benchmark

The models are implemented directly in NumPy to keep the analysis reproducible offline. Each fold fits in log space. A nonpositive feature or target is rejected rather than silently clipped. Apply training-set centering and scaling to log features, use a free intercept and back-transform the fitted log location. The outputs are positive location estimates. No retransformation bias correction or post-hoc clipping is applied.

* The baseline is the exponentiated median log target. Ordinary least squares and ridge (penalty 1) use all five predictors. OLS has just two residual degrees of freedom in an eight-row full-rank fold, which makes extrapolation unstable.
* GP uses a squared exponential kernel with length 2, noise variance 0.25 relative to training log variance, and a constant training mean. The predictive distribution includes observation noise. Probabilities and one-sided 95% limits depend on that assumed model. They have no calibrated guarantee.
* The random forest averages 64 bootstrapped depth-two regression trees with two randomly selected features per node and a minimum of three observations to split. Boosting makes twelve squared-error stump updates with learning rate 0.1. Seeds are fixed by row and target. The [tests](../../tests/adaptive_dmrg/test_forecast.py) include small known regression examples.
* Quantile regression minimizes pinball loss at 0.1, 0.5 and 0.9 by searching affine fits through pairs, with constant candidates and median tie handling. Use last DW for energy and cap, stage time for remaining time and RSS for peak memory. Crossed quantiles are flagged, counted as invalid and never repaired using outcomes. The median is scored as a point estimate.
* The [DW extrapolation analysis](RESULTS.md) provides a separate analytical control at the actual decision checkpoint. It addresses a different time point and does not enter these features.

### Mean absolute errors at M=3000

| Target | Median | OLS | Ridge | GP | Forest | Boost | Quantile 0.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sweep gap, µEh | 23.11 | 91.06 | 37.78 | 24.88 | 24.00 | 21.10 | 19.77 |
| M=4000 replay gap, µEh | 19.11 | 100.68 | 33.31 | 22.04 | 19.92 | 19.22 | 16.86 |
| First recorded cap, states | 556 | 1107 | 856 | 684 | 713 | 881 | 655 |
| Remaining hours | 1.31 | 1.42 | 1.18 | 1.15 | 1.19 | 1.35 | 1.49 |
| Peak RSS, GiB | 9.14 | 24.74 | 14.62 | 11.98 | 11.16 | 11.38 | 4.35 |

The same cap-independent median outperformed all learned models for first observed cap at every observation time. The univariate RSS result warrants a hardware-matched check. At M=3000 the nominal 10–90% replay-gap interval covered only five of nine cases and crossed at one geometry. The GP upper limit for 1.50 Å was 25.94 µEh. At 2.00 Å it was 346.27 µEh against an observed 14.60. This combination of overconfidence and wide uncertainty makes the rule unattractive. Full [predictions](../../results/adaptive_dmrg/prefix_predictions.csv), [errors](../../results/adaptive_dmrg/prefix_errors.csv), [probabilities](../../results/adaptive_dmrg/prefix_probabilities.csv) and [calibration summaries](../../results/adaptive_dmrg/prefix_calibration.csv) preserve poor predictions including large OLS outliers.

## Decisions and fallback

The diagnostic rule flags the **future original M=4000 checkpoint** for possible acceptance if the GP probability is at least 0.95. It still pays for reaching, polishing and replaying M=4000. The retrospective tensor check gates acceptance there. Otherwise the policy pays for the whole baseline. Each prefix is a separate policy, with no repeated chances to stop or preferential use of later forecasts.

| Forecast at M=3000 | Eligible early selections | Violations | Fraction of job time omitted under this rule |
|---|---:|---:|---:|
| 1, 5 or 10 µEh | 0 | 0 | 0% |
| 50 µEh | 3 | 1 | 27.5%, fails reliability |
| 100 µEh | 5 | 1 | 41.3%, fails reliability |
| 1000 µEh | 6 | 0 | 53.5%, same as the simple polish threshold |

At 5 µEh the fixed DW threshold would accept two of nine with no observed miss. The GP accepts none. At 50 µEh even B0 is preferable if violations are unacceptable. The [216 paired records](../../results/adaptive_dmrg/screen_pairs.csv) and [24 policy summaries](../../results/adaptive_dmrg/screen_policies.csv) use the same cost assumptions as [B0–B7](RESULTS.md). Model timing is excluded. None of these percentages is a demonstrated benefit.

The [controller prototype](../../scripts/adaptive_dmrg/controller.py) separates this hypothetical screen from the decision logic for future experiments. It checks integrity and sector evidence, resource headroom, tail stability, two-site DW and representation diagnostics. It can request additional sweeps, an increased cap, a diagnostic, polish or independent validation. Its stop branch requires a domain-calibrated upper limit and passed independent validation of the current state. No model here meets that calibration requirement. The caller must invalidate prior checks after any state change and enforce the campaign budget. The prototype has no solver hooks and cannot start work.

**Next experiment.** Before expanding the model class, test a low-M second representation for distinguishing 1.50 Å from 2.00 Å. Make the diagnostic blind to all high-M results, measure its cost and compare with running the ordinary next stage. The [protocol](EXPERIMENT_PROTOCOL.md) specifies the paired forks and reference challenge.
