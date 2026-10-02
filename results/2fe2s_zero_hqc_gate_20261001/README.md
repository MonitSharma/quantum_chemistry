# Overnight zero-HQC feasibility test

**Update 2026-10-02:** This run stopped. Its disposition is **INCONCLUSIVE /
VALIDATION FAILED**; the recovery stage did not run. See the
[review](REVIEW_20261002.md) and [corrected follow-up](../2fe2s_zero_hqc_gate_20261002/README.md).
The launch details below are historical.

The certified-MPS sampling ceiling is running on `smu_server` under nohup
(PID 3613716). The recovery continuation is also under nohup (controller
PID 3617099), waiting for the completed sample manifest and the occupation
validation gate. It then runs on separate spare CPUs with a ten-hour timeout.
The existing N2 workers remain active. No paid quantum execution was submitted.

Review on 2026-10-02:

```powershell
ssh smu_server 'cd /home/hclau/quantum_chemistry && bash scripts/validation/status_2fe2s_zero_hqc.sh'
```

The server output directory is
`/home/hclau/quantum_chemistry/results/2fe2s_zero_hqc_gate_20261001/`.
Look for `production/sample_validation.json`, `production/gate_result.json`,
`recovery/recovery_result.json`, `recovery/exit_code.txt` and both `nohup.log`
files. Missing results or a nonzero exit code require inspection, not promotion.

Sampling takes approximately 12 minutes at the observed rate; selected-space
eigensolves and bounded recovery may take several hours. The main analysis is
not claimed complete in this launch receipt. No automatic tomorrow reminder
or paid-job promotion has been scheduled.

The saved free Helios-1SC scaffold quotes at 1,000 shots per spin circuit are
207, 367 and 527 HQC for one/two/three blocks, respectively. Both spin circuits
therefore cost 414, 734 and 1,054 HQC. These are unfitted structural probes,
not final trained-circuit prices. See `costing/cost_report.json` for quoted
program hashes, shot counts and the confidence values returned by Nexus.

The test scope, safeguards and interpretation are in [PROTOCOL.md](PROTOCOL.md).
Launch/resource records are in [LAUNCH_RECEIPT.json](LAUNCH_RECEIPT.json).
