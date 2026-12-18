# Archived N₂ results

**Decision.** Test whether a second orbital preparation can expose a false plateau before investing in a learned controller. The cheap diagnostics studied here either miss expensive failures or keep the full schedule on every geometry at tight tolerances. There is measurable work after some already accurate checkpoints. We have no prospective savings measurement.

All comparisons use the [archived normalized replays](../../results/adaptive_dmrg/replays.csv) of the finite-M November states. A positive gap is an earlier energy above this reference. The true distance to the exact ground state is unknown. A replay checks a saved state's energy, not completeness of the variational search.

![Convergence and restart at 2.00 Å](figures/convergence.png)

## The intermediate checkpoint determines which geometry looks unusual

| R (Å) | October M | November M | Replay gap (µEh) | October replay minus last ladder sweep (µEh) | Last October ladder DW × 10⁹ |
|---:|---:|---:|---:|---:|---:|
| 0.80* | 4000 | 5000 | 0.567 | 0.067 | 6.51 |
| 0.90* | 4000 | 5000 | 0.788 | 0.195 | 17.51 |
| 1.00* | 4000 | 5000 | 1.419 | 0.236 | 24.74 |
| 1.10 | 4000 | 6000 | 4.161 | 0.385 | 38.98 |
| 1.20 | 4000 | 6000 | 4.835 | 0.569 | 54.20 |
| 1.50 original | 4000 | 6000 | **151.585** | 2.794 | 257.96 |
| 1.50 refined | 5000 | 6000 | 2.966 | 1.488 | 128.82 |
| 2.00 | 4000 | 6000 | **14.599** | **4.125** | **338.53** |
| 2.50 | 4000 | 6000 | 6.354 | 1.739 | 166.76 |
| 3.00 | 4000 | 6000 | 4.632 | 1.543 | 148.47 |

The starred October Hamiltonians failed the original 10⁻¹² Eh tensor check. November corrected them via direct rotation. These differences are descriptive only. The main stopping analysis forces continuation there. The [endpoint file](../../results/adaptive_dmrg/endpoints.csv) retains all ten observations.

**2.00 Å** has the largest gap among the actual November starting states. Trace the [October progress](../../results/server_campaigns_20261006/n2_d2h_no_campaign_20261006T034945Z/R2-00/progress.json) through the [November restart](../../results/n2_swarm/high_m/R2-00/progress.json) and [audit](../../results/audits/n2_m2_R2-00_independent_verify.json).

| Observation at 2.00 Å | Above final replay (µEh) | Meaning |
|---|---:|---|
| M=4000 last two-site ladder sweep | 10.474 | Optimizer energy before polish |
| First polishing pass | 10.407 | Two-site optimizer |
| First one-site pass | 15.092 | +4.685 µEh at the change of update scheme |
| October polished replay | 14.599 | −108.98518931052013 Eh |
| M=5000 last sweep | 5.352 | Intermediate optimizer value only |
| M=6000 last ladder sweep | 0.547 | Optimizer value before November polish |
| November polished replay | 0 | −108.98520390938528 Eh |

The 4.125 µEh net upward shift before October replay is already visible within the optimizer sequence. The normalized replay agrees with the polished energy to about 1.4×10⁻¹³ Eh. This rules out a replay mismatch of the observed magnitude. A two-site local optimum can move upward when truncation and subsequent one-site optimization change the represented state. There is no stored same-pass before/after truncation pair here to assign that shift uniquely. Subtracting it as a “correction” would discard genuine differences between states.

At 2.00 Å the last two-site ladder weight is about twice that at 2.50 Å. The October final polish changed by just 0.0849 µEh, yet the subsequent high-M work gained 14.599 µEh. A weight of 1.75×10⁻¹⁶ at the end of the one-site M=5000 stage still precedes 5.352 µEh of observed improvement. The final norm is 0.9999999999999983, ⟨S²⟩ ≈ 6.7×10⁻¹⁶ and the 1-RDM trace is 14. The rotated Hamiltonian hash and order are unchanged. The M=6000 stage received eight sweeps here versus six on the other M=6000 paths, so optimizer effort differs too.

An occupation diagnostic Σ nᵢ(2−nᵢ) from final **spatial** occupations rises from 4.99 to 6.08 to 6.26 across 2.00, 2.50 and 3.00 Å. It measures non-idempotency and is neither a bond entropy nor a predictor available at decision time. More fractional occupations alone do not explain the peak. Plausible mechanisms include the interaction of orbital order with truncation and incomplete optimization within a restricted basis. Distinguish them with fixed-M extensions, explicit two-site restarts and independent orderings at equal cost.

**1.50 Å** is the larger failure if every geometry starts at the first M=4000 checkpoint. Refinement and a new ladder through M=5000 account for 148.619 µEh of the 151.585 µEh gap. This intervention changes basis, initialization, optimization time and M together. It cannot isolate an orbital effect. A study beginning with the refined state silently assumes the solver knew to invest in it.

**Historical controls.** All nine earlier Fiedler family reports fail the 10⁻⁸ Eh source identity threshold, with absolute differences of 1.898–18.026 µEh. A separate 3.00 Å audit fails too. Preserve those records. Even [the October directional diagnostic](../../results/n2_phase2/production/directional_20261005/EXPERIMENT_GATE.json) with matching replay failed its retained stability requirement. Reproducibility, fixed-M optimization and representation convergence are separate tests.

## Retrospective stopping experiment

![Resource breakdown and hindsight opportunity](figures/resources.png)

The observed reference path costs **34.297 summed job hours** across nine geometries, about 429.8 scheduled thread-hours. Parallel lanes overlap. These are neither calendar time nor measured CPU hours. The charged components are as follows.

| Phase | Wall seconds | Included components |
|---|---:|---|
| October nine geometries | 34,528 | 852.8 canonical preparation, 28,184.8 timed ladder, 4,425.2 polish, 413.2 replay and remaining wrapper time |
| Original 1.50 Å state's additional refined path | 5,963 | 23.6 basis preparation, 5,034.8 timed ladder, 757.1 polish, 67.3 replay and remaining wrapper time |
| November continuations | 77,282.4 | 1,969 copy, 52,372.0 ladder, 20,604.3 polish, 1,898.4 replay and remaining wrapper time |
| Separate project audit | 5,694.4 | Eight threads, total elapsed including hash checks, transformation and fresh evaluation |

The 20,604 s described as total worker wall in the canonical resource summary matches **polish alone**. We used the receipts and wrapper boundaries without editing the ledger. October lane intervals include unitemized M=250 startup and checkpoint I/O. November 1.00 Å has no DONE marker. Its 4,187.4 s is a component sum including copy and replay, omitting unknown setup, downtime and failed attempts. Other paths use wrapper intervals including overhead. Separate commissioning, proof development, queueing and training are outside these job costs. Checkpoint writing is embedded where timed, without a separable I/O ledger. The audit cost is held fixed even for early stops as a proxy for validating the substitute state. Actual substitute audits and additional diagnostic costs are unknown. October lacks separate fresh spin and particle measurements. All early accepts would still require these checks. The strict scenario gates on available tensor evidence, not full prospective validation.

### Oracle B7

For each tolerance select the first tensor-eligible, replay-matched October state within that absolute gap, otherwise run to November. At 1.50 Å test original first, then refined. This is a lower cost among these archived choices for a fixed audit charge. It uses future labels, excludes unvalidated intermediate sweeps and never changes a schedule.

| Tolerance µEh | Early / 9 | Hours omitted | Fraction | Leave-one-geometry-out range | Worst gap / curve NPE µEh | Ignoring tensor failures |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 0 | 0% | 0–0% | 0 / 0 | 10.5% |
| 5 | 4 | 9.95 | 29.0% | 21.2–34.4% | 4.835 / 4.835 | 42.9% |
| 10 | 5 | 12.49 | 36.4% | 29.8–43.1% | 6.354 / 6.354 | 50.3% |
| 50 | 6 | 16.69 | 48.7% | 43.1–55.4% | 14.599 / 14.599 | 62.6% |
| 100 | 6 | 16.69 | 48.7% | 43.1–55.4% | 14.599 / 14.599 | 62.6% |
| 1000 | 6 | 18.35 | 53.5% | 48.8–60.9% | 151.585 / 151.585 | 67.4% |

At 5 µEh the eligible early points are 1.10, 1.20, refined 1.50 and 3.00 Å. Dropping one geometry at a time diagnoses influence. These are sensitivity ranges, not confidence intervals. The strict curves contain zero deviations at forced continuations, so the non-parallelity error (maximum minus minimum signed gap) equals the maximum here. The largest measured worker peak, 89.68 GiB, occurred in October at 0.90 Å. Its reduction is **zero** in all scenarios. True CPU savings, system-wide memory reduction and speedup remain unmeasured.

### Conventional controls

All rules use the same eligibility and validation assumptions. Thresholds are exploratory, fixed after seeing the archive. [Policy metrics](../../results/adaptive_dmrg/policies.csv) and [individual decisions](../../results/adaptive_dmrg/paired.csv) give all six tolerances. A miss is an accepted state beyond tolerance.

| Rule | Early decisions | Misses in order 1, 5, 10, 50, 100, 1000 µEh | Interpretation |
|---|---|---|---|
| B0 observed schedule | 0 throughout | 0, 0, 0, 0, 0, 0 | By construction |
| B1 last two-site ladder DW ≤ 10⁻⁷ | 2 throughout | 2, 0, 0, 0, 0, 0 | Omits 18.6% under assumptions, only 1.10 and 1.20 Å |
| B2 final polish absolute change ≤ 0.1 µEh | 6 throughout | 6, 3, 2, 1, 1, 0 | At 5 µEh, 3/9 overall and 3/6 accepted early states miss |
| B3 DBSS | Unobserved | — | Per-bond feedback would change the trajectory |
| B4 forward DW extrapolation | 0, 0, 0, 6, 6, 6 | 0, 0, 0, 1, 1, 0 | Linear fits across last 2, 3 and 4 two-site stage ends at M≥1000. Use largest replay-to-intercept distance |
| B5 variance | Unobserved | — | No sweep variance, no defensible substitute |
| B6 cautious physics rule | Same as B4 | Same as B4 | Adds absolute ladder-to-replay shift and twice the last polish change to B4 |

B4 window spread is a model-sensitivity diagnostic, with no probability guarantee. Its range at 2.00 Å is 21.60–26.57 µEh, versus 14.60 observed to a finite reference. At original 1.50 Å the range is 14.28–21.68 versus 151.58 observed. The missing representation change defeats both B4 and B6. A local timing check of B6 including its three fits on in-memory 2.00 Å rows took about 56 µs per call (median of five batches of 500). This excludes data collection, disk and validation.

## Small prediction check

The [leave-one-geometry-out ablation](../../results/adaptive_dmrg/logo.csv) uses one original October M=4000 checkpoint per geometry. Both 1.50 Å records are excluded from training when that distance is held out. We omit the refined record from every model. All nine pairs including short-bond descriptive comparisons are used only for this diagnostic. Log gaps are positive here. Standardize log absolute predictors on the eight training geometries and fit ridge with penalty 1 and a free intercept. No random sweep split, resampling or tuning.

| Features | MAE µEh | Prediction at 1.50 Å µEh |
|---|---:|---:|
| Training geometric mean | 19.58 | 2.93 |
| Last polish change | 18.39 | 7.91 |
| Last two-site DW | 19.47 | 9.22 |
| Both plus absolute replay shift | 19.90 | 9.31 |

More features did not improve the baseline here. The full model also overpredicts 2.00 Å at 33.38 µEh. These are late-checkpoint estimates, not evidence of early-sweep prediction. No estimate of generalization, calibration, minimum M or transfer is warranted. The reference M follows the campaign schedule. Intermediate successes are interval-censored and other paths unobserved.

## Early-sweep follow-up

The [separate early prediction study](EARLY_FORECASTS.md) tests M=500, 1000, 2000 and 3000 with a strict feature cutoff. It finds no advantage for the learned first-cap models over a training median and a high-confidence failure at 1.50 Å. The decision prototype remains offline.
