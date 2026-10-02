# N2 M2500 overnight refinement — prepared 1 October 2026

Production launched 2026-10-01 at 18:42 Singapore and finished 2026-10-02 at 12:43 Singapore. 0.90 Å completed; 3.00 Å was interrupted by the runtime cap. Both retained states now have independent evaluation evidence. See [the final review](../../../../research/n2/phase2/production/REFINEMENT_20261001_REVIEW.md). The preparation protocol below remains the frozen historical plan; it is not an instruction to relaunch this campaign.

The two independently replayed M2000 states are copied into isolated directories. Source result bytes and scratch tensors are hash-checked before and after copying. The runner requires a compatible warm start and cannot silently initialize a random state.

## Calculation

- Geometry anchors: 0.90 and 3.00 angstrom, canonical CAS(14e,28o), SU2 singlet, C1, Fiedler, seed1234.
- Resume schedule [250,500,1000,1500,2000,2500]; only M2500 is new. No lower-M stages are repeated.
- Maximum 24 sweeps; minimum6, final zero-noise tail8. Energy tolerance1e-8 Eh, final Davidson1e-9; stack32 GB.
- Retain BEST by direct expectation of saved tensors; report independent replay energy. No extrapolated energy is promoted.
- No automatic further continuation, M3000 escalation, reverse schedule, full-curve rerun, or quantum job.

## Resource allocation

The replay contraction benchmark selected 18 threads: about159.2 s versus143.9 s on36 threads (1.106x speedup for twice the cores). This is not a full-sweep scaling benchmark.

- 0.90: physical CPUs0–17, memory interleaved across NUMA0,1.
- 3.00: physical CPUs36–53, memory interleaved across NUMA2,3.
- MKL/OpenBLAS/VECLIB1; OMP close/core placement, dynamic threads disabled.
- Per-job sampled process-tree RSS limit180 GiB. Conservative forecasts about145/161 GiB. Fresh preflight needs at least205 GiB free per node pair and410 GiB system available, plus low CPU use.
- Each job has an18-hour wall-clock cap. Guards sample every15s and send TERM, then KILL after30s if necessary; they are not instantaneous OS memory limits.
- Original source checkpoints are preserved even if a refinement is interrupted.

## Detached launch

From the server N2 worktree:

```sh
cd /home/hclau/quantum_chemistry_n2
/home/hclau/quantum_chemistry/.venv/bin/python scripts/runners/n2_anchor_refinement.py --campaign results/n2_phase2/production/refinement_20261001 --check
/home/hclau/quantum_chemistry/.venv/bin/python scripts/runners/n2_anchor_refinement.py --campaign results/n2_phase2/production/refinement_20261001 --launch
```

Launch detaches a nohup controller; it launches nohup workers in separate process groups, saves controller.pid, 0p90.pid, 3p00.pid and dedicated logs, and repeats source/resource checks immediately before production. A prior PID/status/lock blocks automatic duplicate launch. No SSH session needs to remain connected.

## Outcome inspection

Read CAMPAIGN_STATUS.json for PIDs, exit codes, stop reasons and peaks. Read 0p90/FINAL_SUMMARY.json and3p00/FINAL_SUMMARY.json for independently replayed energy, gain over M2000, gap against recorded HCI and optimization convergence. Missing summary means no final verified result yet; a successful exit is not proof of exact ground-state or bond-dimension convergence.

PLAN.json freezes parameters and source hashes; THREAD_CALIBRATION.json retains timings and replay checks. CLONE_MANIFEST.json records byte-for-byte copied scratch files and original source metadata. The smoke_extension directory records a real H4 2→4→8 restart with changed thread count, exact replay, unchanged source, and safe rejection of incompatible restart metadata.
