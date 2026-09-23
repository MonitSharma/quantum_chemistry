# M=4000 Block2 run files

The M=4000 calculation is a classical Block2 SU(2)-DMRG run on the canonical
2Fe–2S `(30e,20o)` FCIDUMP pinned in `configuration.json`. It is warm-started
from the replay-certified M=2000 `KET_BEST`; the server launcher copies and
fingerprint-checks that state before use.

The first M=4000 sweep was retained as production sweep 1. Its resource probe
passed: 730.6 s DMRG time, 896.9 s including the persisted-MPS expectation,
106.3 GiB peak RSS, 468.5 GiB MemAvailable after the sweep, and a clean
checkpoint reload. The same trajectory continued automatically. See
`probe_result.json` for the measured gates. Do not infer final convergence from
the probe.

## Useful files

- `configuration.json`: exact Hamiltonian, orbital order, source state, solver,
  core, and threshold metadata.
- `probe_result.json`, `probe_time.txt`: first-sweep resource and checkpoint
  integrity evidence.
- `production_history.json`: live atomic history on the HPC server. It changes
  after each sweep and is not suitable for committing while the job is active.
- `production_result.json`, `production_summary.json`, `REPORT.md`,
  `replay_certification.json`: produced after optimization/replay finish.
- `run_m4000_production.py`, `replay_one.py`, `finalize_report.py`: workflow
  implementation.
- `environment.txt`, `production_time.txt`, `dmrg_stdout.log`: run provenance
  and logs. Large scratch/checkpoint trees and PID files must stay out of Git.

Check live progress with:

```bash
ssh lhc-server 'cd /home/hclau/quantum_chemistry && bash scripts/status_2fe2s_dmrg_m4000.sh'
```

The overall result remains provisional until cycle convergence (or the sweep
cap), independent fresh-process replay of both `KET` and `KET_BEST`, and the
final scientific/provenance review are complete.
