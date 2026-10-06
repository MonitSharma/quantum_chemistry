# N2 copied-state diagnostic — 5 October 2026

Launched **2026-10-05 14:18 Singapore (06:18 UTC)** with nohup. Controller PID **1495158**, initial gauge worker **1495227**. A fresh SSH session verified detached session IDs, ignored SIGHUP, redirected stdin and logs. OpenMP thread affinities cover physical cores 36–71; NUMA interleave uses nodes 2,3; BLAS is single-threaded. Prelaunch available memory was 489.97 GiB and conservative NUMA pair budget 248.48 GiB, with 0.014% measured average physical-core occupancy. The server offers no detected scheduler command.

The scientific source is the independently replayed 3.00 Å M2500 BEST at −108.96148285727604 Eh, verified against its archived checkpoint file hashes. All work uses copies. The original last-four retained spread **0.310300 µHa** remains a **failed** 0.100 µHa gate. No historical gate or energy is changed by this launch.

## Sequence and safeguards

1. Evaluate stored two-site form and equivalent one-site left/right end-center forms without optimization. Check normalized energy, norm and overlap fidelity; replay each saved state separately.
2. If the equivalent-form audit passes, perform four one-site, zero-noise M2500 sweeps, Davidson squared-residual threshold 1e−10, cap 180 GiB process-tree RSS and eight hours. Independently replay the saved best state.
3. Only a new evidence certificate with energy/replay agreement ≤1e−8 Eh, fidelity agreement ≤1e−8, last-four retained spread ≤1e−7 Eh and consecutive Ritz differences ≤1e−8 Eh permits the bounded M3000 experiment. Preserve the original failure.
4. Conditional M3000: maximum twelve two-site sweeps, noise 1e−6, 1e−7, 1e−8 then zero, Davidson squared-residual threshold 1e−9, cap 220 GiB and 24 hours, independent final replay. One-site→two-site conversion must preserve energy first.

Every stage rechecks CPU occupancy, NUMA and global memory, scratch and active processes; sampled guards preserve 15 GiB system memory. Each worker has nohup, its own process group, dedicated log and PID. Gauge caps are three hours each; replay caps two hours each. Stages are serial. Completion by tomorrow is not guaranteed.

No larger-M 0.90 Å job is launched. The M2500→M3000 change remains 3.500726 µHa; memory estimates with 15% margin exceed the current two-node cap at M3500 and M4000. See the completed scientific review and plots.

## Validation and reproducibility

The actual H4 validation in `validation_H4/` passed equivalent forms, independent replays, four one-site zero-noise sweeps, return to two-site optimization, and a final independent replay. Tests: 28 passed, one skipped. The initial H4 attempt exposed a mixed-site-type overlap alignment loop; only that validation worker was terminated. Its failure status and diagnosis are preserved. The corrected overlap uses a separate reference copy with matching site type and canonical center; no N2 production run was started with the defective overlap path.

The production source and helper SHA256, source Git commit, original checkpoint hashes, original failed-summary digest and parameters are frozen in PLAN.json. LAUNCH_RECEIPT.json records the command. LAUNCH_VERIFICATION.json records the independent-session detach and affinity check. The scientific figures' input and output hashes were verified on the Linux server after correcting Windows path/newline portability.

## Tomorrow's inspection

From `/home/hclau/quantum_chemistry_n2`, read:

```
cat results/n2_phase2/production/directional_20261005/CAMPAIGN_STATUS.json
cat results/n2_phase2/production/directional_20261005/EXPERIMENT_GATE.json
ls results/n2_phase2/production/directional_20261005/*_STATUS.json
tail -60 results/n2_phase2/production/directional_20261005/controller.log
```

EXPERIMENT_GATE.json appears only after the audit and polish complete. Per-job status records report sampled memory, exit code and stopping reason; individual stage logs hold detailed output. The M3000 directory and final summary exist only if that stage becomes eligible and completes. Missing results do not imply success.

[Completed scientific review](../../../../research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md) · [Implementation](../../../../scripts/runners/n2_directional_diagnostic.py)
