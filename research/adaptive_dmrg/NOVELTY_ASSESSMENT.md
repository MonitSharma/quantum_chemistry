# Novelty assessment

**Recommendation — pursue a falsifiable benchmark of reliable checkpoint selection.** Treat learning as one challenger. The [primary literature](LITERATURE_REVIEW.md) already covers dynamic state selection, extrapolation, learned energy corrections, adaptive optimizer depth, entanglement-guided preprocessing and rejection under uncertainty.

| Proposal | Assessment | Evidence required for a contribution |
|---|---|---|
| Predict the remaining energy from low-M DMRG | Direct overlap with [Golub et al.](https://doi.org/10.1021/acs.jpclett.5c00207) | Compare to their feature family when available. Demonstrate a distinct decision benefit beyond a scalar correction. |
| Increase M when DW exceeds a threshold | Longstanding [DBSS](https://doi.org/10.1103/PhysRevB.67.125114) and schedule-control territory | Show an advantage over an implemented, tuned local controller at equal reliability. |
| Separate optimizer, retained, polished and freshly replayed energies by decision time | Potential dataset and methods contribution | Release trajectories including failed gates and resource accounting. Quantify how often substituting the sweep label changes decisions. |
| Detect when orbital re-preparation beats continuing | Plausible mechanistic contribution | Matched forks from the same starting information. Charge the extra RDM, rotation, restart and additional validation. Replicate beyond 1.50 Å. |
| Jointly predict feasibility and cost with a conservative fallback | Potential systems contribution | Prospective risk control on whole trajectories and measured gain over strong deterministic alternatives, including feature overhead and failed attempts. |
| Generalize across molecules | Unsubstantiated | Hold out entire molecular and representation families. Include failures to transfer and explicit abstentions. |

## Falsifiers

* M and the ordinary two-site DW may already explain all actionable improvement. If a learned rule fails to outperform these controls at equal reliability, retain the conventional rule.
* A nearly stationary state may be confined to an unsuitable subspace. No amount of training on the same path can identify the unobserved alternative without information about other representations.
* Preparation and replay may dominate short runs. If the predictive diagnostics consume the entire avoided tail, the efficiency hypothesis fails.
* The final available checkpoint may improve under another search. A reference-dependent policy can be reproducible yet consistently choose poor states. Independently challenge the reference and report sensitivity to replacement.

A publishable negative result would quantify when conventional diagnostics fail on retained states and show which failures survive controlled restarts. The current nine-point study motivates that experiment. It cannot establish priority or transferable performance.
