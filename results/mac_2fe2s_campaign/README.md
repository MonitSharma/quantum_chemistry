# Mac 2Fe2S local campaign

This directory contains a new, non-submitting local sentinel run for the 2Fe-2S
quantum proposal pipeline. It is separate from the historical provider-result
directories under `results/budget_sqd_2fe2s/`.

## Run

- Source branch: `2fe2s`
- Source commit: `714fc69`
- System: frozen 2Fe-2S 40-qubit, `(N_alpha, N_beta) = (15, 15)` active-space system
- Local sampling: 16 circuit streams, 100 shots per stream
- Noise model: independent bit-flip probability `0.05`
- Provider jobs: `0`
- Emulator HQC: `0`
- Physical Helios jobs: `0`

Command:

```text
./.venv-qtm/bin/python scripts/validation/run_local_sampling_campaign.py \
  --shots 100 --noise 0.05 --output results/mac_2fe2s_campaign
```

The local ideal/noisy streams are internal offline sampling, not a Nexus
emulator result. The strict augmentation rows deliberately retain a
`support_shortfall` when the sampled support is insufficient; no fallback
determinants are promoted into the strict primary result.

See `local_sampling_results.json`, `score_ablation.json`, and
`strict_no_fallback_augmentation.json` for the machine-readable outputs.
