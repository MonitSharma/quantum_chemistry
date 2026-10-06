# N2 corrective campaign — 2026-09-29

Worktree: /home/hclau/quantum_chemistry_n2, branch n2.
The original dirty 2fe2s worktree is preserved.

## Inputs and implementation
Nine FCIDUMPs were recovered from the manifest's pinned source commit.
Only files matching the recorded SHA-256 were accepted; LF-to-CRLF restoration
was necessary to reproduce the original bytes. See INPUT_RECOVERY.json.
Historical retained MPS tensors remain absent, so this campaign cannot provide
fresh certificates for the old nine-point curve.

SOURCE.patch and PRODUCTION_SOURCE.json identify the modified solver.
The base Git commit alone does not contain these changes.
SMOKE_LAUNCH.json preserves the exact smoke-start source hashes.
Subsequent changes preserve rejected-resume metadata and source snapshots;
the retained-energy selection algorithm is the same.

The implementation fixes ordering-hash resume compatibility and records hashes
for fresh runs. Top-M continuation preserves source tensors and source metadata,
runs one extra zero-noise block, and does not repeat lower M stages.
BEST and the optimization KET use independent tags. BEST is selected by actual
retained-state expectation, while Ritz energies remain separately recorded.

## Verification
- Focused persistence/resume tests: focused_tests.log.
- Real one-core H4 continuation: tiny_continuation_v2_validation.log.
- Both source and continued tiny MPS states replay with zero energy difference.
- Incompatible continuation leaves the existing result bytes unchanged.
- N2 production additionally requires the independent smoke replay to pass.

## Execution
campaign_controller.py runs under nohup and survives SSH disconnection.
Each calculation has its own nohup command, log, PID, and NUMA binding.
0.90 A uses physical cores 0–17 and memory node0.
3.00 A uses physical cores 18–35 and memory node1.
OMP=18; MKL/OpenBLAS/VECLIB=1; close binding; core placement.
Resources are rechecked immediately before production and continuation.

After the M250→500 smoke replay passes the 1e-8 Eh gate, both anchors launch
with unchanged n2_production_v1: M250,500,1000,1500,2000; 6–20 sweeps;
SU2; Fiedler; seed1234; energy tolerance1e-8; final Davidson1e-9.
No reverse schedule or observables are requested.
The solver checks the 100 GiB next-stage RSS gate. The controller additionally
samples each production process tree every 15 seconds and sends SIGTERM if
its RSS reaches 100 GiB. This sampled guard is not an instantaneous OS hard cap;
an interrupted current stage may be incomplete, while earlier saved stages remain.

A valid replay with unconverged M2000 permits exactly one additional block of
20 zero-noise sweeps, after a fresh resource check. The source MPS is archived.
Failure or continued nonconvergence does not trigger further compute.

## Outputs
- CAMPAIGN_STATUS.json: current state, child PIDs, logs, failures, peak RSS.
- SMOKE_GATE.json: prerequisite replay evidence.
- CERTIFICATE_0p90.json and CERTIFICATE_3p00.json: retained tensor hashes,
  replay energy, provenance, and optimization convergence status.
- ANCHOR_COMPARISON.json: replayed energy differences from supplied HCI anchors
  (-109.0626004 Eh at 0.90 A, -108.9614962 Eh at 3.00 A).

A retained-state certificate verifies identity and reproducibility, not exact
ground-state energy or representation convergence. Existing historical JSON
reports cannot replace the missing historical tensors.

## Deferred refinement decision
No M>2000 job is launched. After anchor replay, compare energy gains,
discarded weights, strict convergence and measured peak memory.
Potential M2500 refinement requires its own frozen profile and source certificate.
Use a conservative measured-RSS × (2500/2000)^2 × 1.2 forecast; a forecast
above 100 GiB blocks launch. Prioritize 0.90/3.00, then consider 1.50/2.00
only if the evidence justifies more work. Do not automatically rerun nine points.

## Live status

This command reads the current campaign state from PowerShell:

```powershell
ssh smu_server "cat /home/hclau/quantum_chemistry_n2/results/n2_phase2/production/corrective_campaign_20260929/CAMPAIGN_STATUS.json"
```

The local JSON copies in the Windows repository are snapshots from sync time.
