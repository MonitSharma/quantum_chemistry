# 2Fe–2S figures

## Current closeout: 2026-10-02

These plots show classical zero-HQC diagnostics, not accepted quantum energies.

![Recovery and numerical checks](zero_hqc_recovery_closeout.png)

All 30 stages completed; none passed all gates. Gaps use the recorded HI-VQE
comparison, not a verified global quantum record. The HF control has a different
support size and is not a matched-size attribution result. Initial HF's exact
zero residual and spin values are omitted from logarithmic panels.

![Validated sampling](zero_hqc_sampling_validation.png)

24,576 draws passed the six-standard-error plus 0.003 occupation tolerance.
Conversion preserved source energy. This does not establish finite-subspace
energy quality or prove every aspect of the joint sampling distribution.

Reproduce: `python scripts/validation/plot_2fe2s_zero_hqc_closeout.py`.
Sources: compact committed JSON under `results/2fe2s_zero_hqc_gate_20261002/`.
Outputs: PNG/SVG, `CLOSEOUT_SUMMARY.json` and `recovery_stages.csv`.

## Historical figures

Other figures retain their original report scope. Failed-gate raw energies
are not inserted as new quantum records. Core-oracle final plots are in
`../progress/2026-09-27-final/`; their final decision controls over historical
live-state manifests that still say `RUNNING`.
