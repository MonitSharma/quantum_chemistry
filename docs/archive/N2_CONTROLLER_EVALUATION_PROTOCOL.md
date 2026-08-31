# N2 ML controller: frozen evaluation protocol

The controller lane is now **evaluation-ready but intentionally not
training-ready**. The executable contract is
`chemistry/reduced/evaluate_n2_controller.py`; it validates controller dataset
v2 and writes a hash-frozen protocol and audit without fitting or selecting a
model.

## Decision and admissible information

For one chemistry context and one declared resource kind, the future controller
will rank available circuit, shot-count and frozen-recovery actions, then choose
one action before observing an outcome. Only the explicit context/action
feature allowlist in the contract may be used. Energies, errors, valid-sector
rates, recovered support, runtime, realized HQC, status, job identifiers,
sample hashes and random seeds are forbidden at decision time.

All rows sharing a chemistry, sample or split group are indivisible. Nested
shot prefixes and recovery-grid views count as one uncertainty cluster, not
independent observations.

## Reference and domain separation

Reduced-space FCI and geometry-specific reduced-space FCI form the primary
error stratum. The six retained-MPS rows use an independent tracker HCI
comparison value and are secondary/report-only. They cannot enter the primary
error model or a pooled headline metric.

Local ideal proxies, local bit-flip proxies, selected-subspace classical rows,
retained-MPS rows, ideal Helios and noisy Helios are separate evidence domains.
Actual HQC, two-qubit-gate-times-shot proxies and shots-only resources are also
separate resource kinds.

## Frozen objective and baselines

The decision score combines within-candidate-set midrank losses:

- energy error: 65%;
- invalid particle-sector fraction: 20%;
- resource: 15%.

Missing error excludes a row from primary scoring. Missing support removes that
term and renormalizes the remaining weights. Missing HQC falls back to the
gate-shot proxy and then shots, with the resource kind retained so unlike costs
cannot be pooled.

The frozen outcome-blind baselines are fewest shots, lowest gate-shot proxy, the
predeclared reps2/HF/one-iteration/no-cap incumbent, and a deterministic
hash-choice baseline. Metrics are group-balanced prediction error, decision
regret, Pareto-front selection rate, chemical-accuracy hit rate where
applicable, and resource-cap violations. Confidence intervals use a
2,000-resample cluster bootstrap over `split_group_key`.

## Prospective, no-retuning test

After every readiness gate passes, a separate trainer may:

1. fit on the R=3.0 train groups only;
2. use R=1.1 validation once to choose one predeclared configuration;
3. open the R=1.5 test once; and
4. evaluate without retraining on a new geometry or independent emulator sample
   stream whose hash was absent at the freeze point.

Features, objective weights, recovery policy, filters, thresholds and seeds
must not change after validation or test outcomes.

## Current blocking gate

Controller v2 records
`helios_noisy_replication_or_shot_curve=false`. One completed noisy point is
not an independent replication or response curve. Therefore no controller may
be trained or selected yet, even though the dataset/interface and evaluation
harness are complete.

Reproduce the audit from WSL:

```bash
python chemistry/reduced/evaluate_n2_controller.py \
  --dataset /home/monitsharma/n2-ai-dataset/controller_ready_v2/N2_CONTROLLER_DATASET.json \
  --output-dir results/controller_evaluation_v1
```
