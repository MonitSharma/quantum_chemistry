# N₂ detached follow-up — 2 October 2026

Completed 2026-10-03 04:05 Singapore: 0.90 Å M3000 finished; 3.00 Å stopped at the failed retained gate. Historical launch record: launched with nohup on 2026-10-02 at 15:40 Singapore (07:40 UTC). Controller PID 4099016. A new SSH session verified both worker processes, detached session IDs, SIGHUP handling and physical-core thread affinity. This is a launch-time record; read CAMPAIGN_STATUS.json for current progress.

## Scope and sequence

| Lane | Work | Threads/cores | Memory placement | Caps |
|---|---|---|---|---|
| 0.90 Å | Verified M2500 copy → M3000, maximum 12 sweeps | 18 / 0–17 | NUMA 0,1 | 190 GiB sampled RSS; 24 hours |
| 3.00 Å | Identical-source one-sweep benchmark at 18 and 36 threads | 36–53 then 36–71 | NUMA 2,3 | 180 GiB; 2 hours each |
| 3.00 Å | Original audited BEST copy → 8 zero-noise M2500 sweeps | Select 36 only for ≥1.20× measured sweep speedup and consistent retained energies; otherwise 18 | NUMA 2,3 | 180 GiB; 10 hours |
| 3.00 Å | Independently replayed M2500 continuation → M3000, maximum 12 sweeps | Selected above | NUMA 2,3 | 220 GiB; 24 hours |

The 3.00 Å M3000 stage requires a final independent replay match and a last-four-zero-noise retained-energy spread ≤1e-7 Eh. This is a practical escalation gate, not an exactness or representation-convergence certificate. A failure preserves evidence and stops that lane for review. The benchmark uses one actual optimization sweep from an identical source per thread setting, measures DMRG-only wall time, and separately reports retained energy. It does not establish repeated timing confidence or M3000 scaling. Its states do not replace the original audited continuation source.

M3000 uses noises 1e-6, 1e-7, 1e-8, then zero for the remaining sweeps; Davidson threshold 1e-9, block2 arena 32 decimal GB. Each stage evaluates its input state against the verified source energy before optimization. Every completed sweep atomically saves the optimizer energy, normalized retained energy, norm, discarded weight, noise, direction metadata, timing and working/BEST file hashes. A fresh process evaluates a hash-verified copy of the final BEST checkpoint. Original anchor tensors remain unchanged.

## Resource policy and detach behavior

Preparation measured physical-core occupancy, NUMA memory and reclaimable inactive file cache, system available memory, scratch space and active jobs. No scheduler commands were available. BLAS uses one thread. The 2Fe2S cores 18–25 are preserved. Memory-growth forecasts are approximately 184.32 GiB and 210.90 GiB for M3000; these are extrapolations from observed M2500 process-tree RSS with M² scaling and 15% headroom, not measurements. Resource gates run again before every stage. A busy core allocation or insufficient memory stops its lane rather than oversubscribing it.

All production processes use nohup, detached sessions/process groups, redirected stdin, dedicated logs and recorded PIDs. Lane controllers launch their own detached workers and monitor sampled process-tree RSS every 15 seconds. They stop their own process group on RSS/runtime limits or if system available memory falls below 15 GiB, sending TERM then KILL after 30 seconds. These are sampled safeguards, not instantaneous OS limits. The top controller waits for both independent lanes and the evidence audit; maximum planned sequential work in the 3.00 Å lane is 38 hours plus small resource/setup overhead. Completion by tomorrow is not guaranteed.

## Evidence recovery outcome

The available project trees were searched for checkpoint info files, FCIDUMP files and relevant archives. All nine live Hamiltonians are present, but the historical 5c80... FCIDUMP bytes were not located. Physical equivalence remains NOT_ESTABLISHED; hash-only evidence is insufficient. The seven older geometry source records survive, but their retained tensors were not located. Their previous replay mismatch evidence remains historical and cannot be repaired without the original tensors. No random-start runs are launched as replacements and no missing replay is marked successful. Canonical metadata now records MPS availability as false for these seven states on the current server.

## Validation and inspection

A real H4 test exercised four persisted sweeps, a fresh-process final replay and source preservation. A separate real child-process test exercised runtime termination by process group. The preparation copies are byte-verified, and PLAN.json freezes source metadata, implementation hashes, source commit, parameter sequence and forecasts.

Read CAMPAIGN_STATUS.json, controller_0p90.log, controller_3p00.log and per-job *_STATUS.json files for live state. Read each job's SWEEP_PROGRESS.json and SWEEP_*.json for retained energies. FINAL_SUMMARY.json exists only after all requested sweeps and final replay pass. LANE_*.json distinguishes completion from stopped-for-review. Missing final output never means certification. Review final energies and norm checks before updating canonical numerical results.

## Links

- [Frozen plan](PLAN.json)
- [Preparation resource checks: 0.90 Å](PREPARE_RESOURCE_CHECK_0p90.json), [3.00 Å](PREPARE_RESOURCE_CHECK_3p00.json)
- [Real H4 validation](SMOKE_VALIDATION.json)
- [Runtime guard validation](GUARD_VALIDATION.json)
- [Historical Hamiltonian search](FCIDUMP_SEARCH_AUDIT.json)
- [Seven-geometry evidence search](SEVEN_GEOMETRY_EVIDENCE_AUDIT.json)
- [Workflow implementation](../../../../results/reviews/20261002/n2_followup_campaign.py)

- [Launch receipt](LAUNCH_RECEIPT.json)
- [Independent SSH-session detach verification](LAUNCH_VERIFICATION.json)
