# Programme roadmap

The research target is the cost of returning a retained state with independently verified properties. An accurate scalar extrapolation is useful for a decision but cannot replace a wavefunction.

| Phase | Deliverable | Evidence required to advance |
|---|---|---|
| 0–2. Archive | [Inventory](DATA_INVENTORY.md), [prior work](LITERATURE_REVIEW.md), [normalized data](../../results/adaptive_dmrg/), [limitations](RESULTS.md) | Current release is development-only. Preserve conflicts and failed gates |
| 3. Conventional methods | B0–B7 at all six tolerances, with reverse fits, true DBSS and measured variance on a subset | Reproduce baseline endpoints, instrument costs and verify local truncation semantics. New work requires a separate launch decision |
| 4. Prediction | Predict remaining replay improvement, first qualifying cap, probability of passing, remaining time and peak RSS at prespecified prefixes | Obtain multiple independently replayed caps per path. Report a bracket or censoring for the first qualifying M and time. Test against a constant and simple analytical fits |
| 5. Action selection | Deterministic policy, then an uncertainty-aware challenger with conventional fallback | Run matched branches from shared inputs. Reject savings claims without prospective CPU and wall measurements. Defer reinforcement learning until action coverage and simpler baselines justify it |
| 6. Transfer | New N₂ distances → alternate permutations and orbitals → basis and CAS changes → H chains and C₂ → Cr₂ if justified → [2Fe–2S] → [4Fe–4S] | New Hamiltonian hashes and target-specific references at every change. Evaluate frozen zero-shot and separately recalibrated models. Report abstention and failure by regime |
| 7. Scientific evaluation | Paired cost, reliability, uncertainty, ablation and reproducibility report | Release all scheduled outcomes, failed attempts, reference instability and locked analysis. Restrict the claim to tested populations |

## Prediction ladder

First fit interpretable DW and M trends, linear models and regularized log regressions. Next compare small Gaussian processes with explicit observation noise, shallow random forests and gradient boosting, and quantile regression for one-sided decisions. Tune on grouped training data. Selection should minimize held-out decision cost subject to risk, with MAE, Brier score, reliability diagrams, interval coverage and tail errors as secondary metrics. Treat run time and memory as hardware-conditional outcomes and separate them from energy fitting. Assess missingness by campaign. Disallow identifiers that directly reveal which schedule eventually ran.

The current data support a [small ridge ablation](../../results/adaptive_dmrg/logo.csv) and an [offline comparison of early predictions](EARLY_FORECASTS.md). They lack sufficient independent groups for selecting among many models, calibrating a high-confidence controller or testing molecular transfer. More sweeps on the same nine geometries do not solve this. Reserve future unseen groups before modeling. Use exact small systems to check distinctions between finite-reference and exact errors. For iron–sulfur systems check root and spin character before comparing resource demands.

See the [protocol](EXPERIMENT_PROTOCOL.md) for prioritized calculations, proposed thresholds, resource estimates and stop conditions.
