# N₂ anchor refinement review — 2026-10-02

## Results and allowed claims

| Geometry | Independently evaluated retained energy (Eh) | M2000-to-current gain (µHa) | Difference from recorded HCI (µHa) | Outcome |
|---:|---:|---:|---:|---|
| 0.90 Å | -109.062606676067 | 7.1977 | -6.2761 | 24 M2500 sweeps completed; fixed-M solver gate passed |
| 3.00 Å | -108.961482845823 | 35.3415 | +13.3542 | 21/24 sweeps completed; interrupted during sweep 22 |

Energies are retained-state expectations, not pre-truncation optimizer Ritz energies. For 3.00 Å the last logged Ritz energy is -108.961487443100 Eh; it is diagnostic only. Its last completed sweep discarded weight is 4.86083e-07; that value is not assigned to the saved BEST checkpoint. BEST's sweep index and discarded weight are unknown because the stage did not finish writing metadata.

The 0.90 Å replay agrees with the saved direct expectation within 1.42e-14 Eh. Its final retained sweep directions still differ by approximately 0.135 µHa, so the fixed-M solver gate is distinguished from retained-state stability and bond-dimension convergence. The 3.00 Å BEST checkpoint was loaded in two fresh processes; normalized energies differ by 0 Eh. Norm squared values are 0.9999999999999969 and 0.9999999999999969. This validates the stored state; it does not complete the interrupted optimization.

No exact-ground-state certificate, full nine-point certification, speed advantage over HCI, or quantum advantage is claimed. The references are the geometry-matched values recorded in the repository ledger, not a newly surveyed literature record. Historical/live FCIDUMP equivalence remains unresolved; these calculations use the live geometry-specific hashes, checked against their own archived metadata.

The published issue bodies were checked through the web reader on 2026-10-02: [0.90 Å HCI](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/195) records -109.0626004 Eh and [3.00 Å HCI](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188) records -108.9614962 Eh, matching the ledger. The reported HCI runs used 4480 cores; their wall times cannot be compared directly with this 18-thread refinement, which also inherits earlier M2000 preparation. The [3.00 Å HI-VQE issue](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115) matches the recorded -108.9612287 Eh. This is a check of the served issue bodies, not a comprehensive or uncached survey of new submissions.

## Provenance and recovery

- 0.90 Å FCIDUMP: `3c45f4fcfad72abc12c9bc450c880f23287dc714030a01f185c7581d302e61a4`.
- 3.00 Å FCIDUMP: `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e`.
- Both use 14 electrons, 28 spatial orbitals, SU2 with 2S=0, and the recorded orbital permutation and core energy.
- The FCIDUMP constant term was parsed for both anchors and matched their recorded `ecore` within 1e-12 Eh. It is included once in the replay MPO; energies are reported using that file's total-energy convention.
- Original source checkpoints were copied and byte-verified before refinement. The preparation manifest, original source metadata, frozen plan, launch record and controller outcomes are retained.
- The original 0.90 Å worker exited 1 after DMRG completed because a nested replay inherited a restricted CPU affinity. The `numactl --all` repair and a real affinity regression check are recorded. Only replay was repeated; DMRG was not rerun.
- 3.00 Å exited by SIGTERM (-15) at the 18-hour cap. Peak sampled process-tree RSS was 127.35 GiB, below its 180 GiB cap. The runtime-stop classification is an inference from the timestamps and memory evidence; the original controller's combined memory/runtime wording is preserved.
- Before audit, all 88 BEST files, raw result metadata, production log, plan and controller status were hashed. Each fresh process loaded its own byte-verified copy. Source hashes were checked again after both evaluations. Evaluation writes occurred only in audit scratch copies.
- The first evaluation attempt exhausted the replay helper's 8 GB block2 arena and aborted. Its manifest and error log are retained under `interrupted_checkpoint_audit_arena8gb_failure`. The successful attempt explicitly requested a 32 GB arena; the default helper setting remains 8 GB for existing callers. This was an allocation limit inside block2, not exhaustion of server RAM or proof of checkpoint corruption.
- The raw 3.00 Å `result.json` is archived in the audit directory. Its current status is reconciled to `partial`. Completed stage histories describe the earlier M2000 run; stale top-level energy fields and the old MPS manifest are invalidated because the working KET was modified during interrupted M2500. Only KET_BEST has been audited. Its M2500 energy is separate, with no fabricated completed-stage entry or optimizer/checkpoint match flag.

## Resources and reproducibility

Production used 18 physical cores per anchor, BLAS=1, 32 GB block2 stack setting, and two NUMA memory nodes per job. Peaks were 111.30 GiB (0.90 Å) and 127.35 GiB (3.00 Å), sampled by the controller across process trees. They are observed samples, not continuously measured maxima. The 0.90 Å calculation took 14.9965 hours; 3.00 Å was capped at 18 hours. Historical stage metadata include earlier work, so aggregate inherited fields should not be read as incremental refinement cost.

The frozen plan records M2500, maximum 24 sweeps, minimum 6, eight final zero-noise sweeps, energy tolerance 1e-8 Eh, and final Davidson threshold 1e-9. The 18-versus-36-thread preparation experiment measured replay contractions, with only about 10.6% speedup from doubling threads. Full-sweep scaling is unmeasured. The audit uses the original Hamiltonian reconstruction and ordering code but fresh driver instances; it is a repeatability check within the same software implementation, not an independent solver cross-check.

Audit command (from the server N₂ worktree):

```sh
nohup /home/hclau/quantum_chemistry/.venv/bin/python -u results/reviews/20261002/audit_n2_interrupted_checkpoint.py > audit.log 2>&1 &
```

The audit script refuses an existing output directory to prevent overwriting evidence. To reproduce, preserve the archived directory and adapt the output path in a reviewed copy of the script. The script records hashes, software source commit, copied file manifests, two evaluations and comparison tolerance. It performs no optimization. Git stores compact metadata and logs; MPS tensors remain on the server and their hashes are committed. Cloning GitHub alone cannot reproduce energies without those tensors and FCIDUMPs.

## Evidence

- [Frozen plan](../../../../results/n2_phase2/production/refinement_20261001/PLAN.json)
- [Controller outcome](../../../../results/n2_phase2/production/refinement_20261001/CAMPAIGN_STATUS.json)
- [0.90 Å summary](../../../../results/n2_phase2/production/refinement_20261001/0p90/FINAL_SUMMARY.json)
- [0.90 Å replay recovery certificate](../../../../results/n2_phase2/production/refinement_20261001/0p90/REPLAY_RECOVERY_CERTIFICATE.json)
- [3.00 Å summary](../../../../results/n2_phase2/production/refinement_20261001/3p00/FINAL_SUMMARY.json)
- [3.00 Å repeated-state audit](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/AUDIT_REPORT.json)
- [Audit source and tensor hashes](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/MANIFEST.json)
- [Implementation hashes and environment](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/IMPLEMENTATION_AND_ENVIRONMENT.json)
- [Replay implementation delta from the recorded base commit](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/AUDIT_CODE.patch)
- [Core-energy convention check](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/CORE_ENERGY_CHECK.json)
- [External reference check](../../../../results/reviews/20261002/N2_REFERENCE_CHECK.json)
- [Audit implementation](../../../../results/reviews/20261002/audit_n2_interrupted_checkpoint.py)

The standard analysis CLI now accepts `--stack-memory-gb`, and the refinement runner requests 32 GB for its final replay. This prevents the same arena-allocation failure on future 3.00 Å refinements. The exact implementation used for this audit is preserved by its base commit, patch and hashes (apply the archived patch to that base with `git apply --unidiff-zero`); the later CLI wiring does not change the evaluated Hamiltonian or state.

## Next work

Continue a verified copy of 3.00 Å BEST for a small bounded zero-noise M2500 experiment, with per-sweep retained-energy persistence and a final independent replay. Measure full-sweep scaling before selecting additional threads. Then test larger-M stability under a measured memory budget and resolve the seven historical curve replay mismatches. No new production calculation was launched during this review.
