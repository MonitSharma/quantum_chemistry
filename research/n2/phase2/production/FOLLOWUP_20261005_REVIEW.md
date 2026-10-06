# N₂ completed follow-up and next experiment — 5 October 2026

The 2 October campaign finished on 3 October at 04:05 Singapore. The 0.90 Å lane completed; the 3.00 Å lane stopped at its retained-state stability gate. No 3.00 Å M3000 run was launched by that campaign.

| Geometry | Retained bond dimension | Independent energy (Eh) | Change from source (µHa) | Difference from recorded HCI (µHa) | Last-four zero-noise spread (µHa) | Gate ≤0.100 µHa |
|---|---:|---:|---:|---:|---:|---|
| 0.90 Å | 3000 | −109.06261017679297 | −3.500726 | −9.776793 | 0.089434 | Passed |
| 3.00 Å | 2500 | −108.96148285727604 | −0.011453 | +13.342724 | 0.310300 | **Failed** |

Both final states were independently replayed using the recorded live FCIDUMP and orbital ordering. Their norms agree with one to floating-point precision. Source checkpoint preservation was verified by SHA256. These are retained-state variational energies, not optimizer Ritz energies. A fixed-M stability pass is not representation convergence, a spectral enclosure, or an exact-ground-state certificate. HCI values are finite-method comparison references; a lower value does not prove exactness or a runtime advantage.

## Directional diagnosis at 3.00 Å

The last two forward energies differ by only +0.001232 µHa and the last two backward energies by +0.003886 µHa. Their forward/backward separation remains about 0.310 µHa. Stable same-direction tails motivate a gauge and truncation diagnosis, but do not establish its cause. The actual optimized directional checkpoints are different physical states; equivalent forms of one saved state must first be tested separately.

The new detached workflow hashes and copies the original BEST, evaluates its stored form and equivalent one-site forms at both end centers without optimization, checks normalized overlap fidelity and energy agreement (1e−8 Eh and 1e−8 fidelity tolerance), and independently replays each saved form in a fresh process. It then performs **four one-site zero-noise M2500 sweeps**, with Davidson squared-residual threshold 1e−10, retaining and independently replaying the best state. It requires the same last-four retained spread ≤1e−7 Eh and consecutive Ritz changes ≤1e−8 Eh before allowing a distinct bounded M3000 experiment. The original failed summary remains immutable. Failure in any audit stops escalation and preserves diagnostics.

The conditional M3000 experiment has at most twelve two-site sweeps, noise 1e−6, 1e−7, 1e−8 then zero, Davidson squared-residual threshold 1e−9, a final independent replay and unchanged retained-state gate. It is an experiment to assess representation sensitivity, not a convergence claim. Conversion from the polished one-site state to two-site form is checked for energy preservation before optimization.

## 0.90 Å decision and resources

The 3.500726 µHa M2500→M3000 change exceeds the 0.089434 µHa within-M3000 tail spread. Increasing M remains scientifically relevant, but the current evidence does not justify a convergence certificate or a reliable extrapolation. No higher-M 0.90 Å job is scheduled in this campaign. First specify the desired energy accuracy and check memory placement against measured usage.

Observed peak process-tree RSS was 156.98 GiB at 0.90 Å M3000 and 127.20 GiB at 3.00 Å M2500. M² scaling of the 0.90 Å peak with 15% planning margin gives about 245.7 GiB for M3500 and 320.9 GiB for M4000. These are planning estimates, not measurements; they exceed the proposed 220 GiB two-node cap. A later larger-M trial requires a separate resource plan, potentially using all four NUMA nodes serially, rather than assuming more threads solve the memory constraint.

At 3.00 Å M2500, one identical first sweep took 2710.12 seconds with 18 threads and 2195.50 seconds with 36 threads: 1.234× speedup. This has one sample per setting and cannot establish repeated timing statistics or M3000 scaling. The new workflow uses 36 physical cores (36–71), NUMA nodes 2,3, and one BLAS thread. Each stage rechecks occupancy, conservative NUMA memory, system memory, scheduler availability, active processes and disk space. Gauge workers have 3-hour caps, replays 2-hour caps, polish 8 hours/180 GiB, and conditional M3000 24 hours/220 GiB. Guards sample process-tree RSS every 15 seconds and preserve a 15 GiB system reserve. These are sampled safeguards, not instantaneous OS limits. Total staged work may exceed one night.

## Evidence limitations and reproducibility

Seven historical geometry tensor sets remain missing, so their historical energies are shown with open markers and are not newly validated. Historical 5c80… versus live ec6ce6… Hamiltonian equivalence remains unestablished because historical integral bytes are unavailable. Neither limitation is repaired by the new anchor calculations.

Per-job status files from the older controller could retain stale `running=true` snapshots after successful exit. Those files have been reconciled against final summaries; original snapshots are preserved under `status_reconciliation_20261005`. The controller now writes final exit status explicitly. Top-level completion and live process checks, rather than a stale snapshot alone, establish termination.

Figures are regenerated by `scripts/reporting/build_n2_followup_figures.py` from archived JSON and the canonical ledger, with 300 dpi PNG and vector PDF/SVG exports, sweep CSV and input/output SHA256 manifest. Absolute energies use no fitted corrections. Runtime comparisons use measured sweep time; memory forecasts are visibly marked assumptions.

![Detailed 0.90 Å convergence](../../figures/followup_20261005/0p90_M3000_convergence.png)

![Detailed 3.00 Å convergence and failed gate](../../figures/followup_20261005/3p00_M2500_continuation_convergence.png)

![Representation and resource evidence](../../figures/followup_20261005/representation_resources.png)

Raw evidence: [0.90 Å final summary](../../../../results/n2_phase2/production/followup_20261002/0p90_M3000/FINAL_SUMMARY.json), [3.00 Å final summary](../../../../results/n2_phase2/production/followup_20261002/3p00_M2500_continuation/FINAL_SUMMARY.json). New workflow: [implementation](../../../../scripts/runners/n2_directional_diagnostic.py).

## Detached execution record

Launched 2026-10-05 at 14:18 Singapore, nohup controller PID **1495158**. Fresh-session detach and physical-core affinity were verified. Real H4 validation completed; 28 tests passed with one skipped. [Launch receipt, validation and tomorrow inspection](../../../../results/n2_phase2/production/directional_20261005/README.md). Production is currently at the equivalent-form audit; N2 gauge/polish evidence and conditional M3000 results are not yet available.
