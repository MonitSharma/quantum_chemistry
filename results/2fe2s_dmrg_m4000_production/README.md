# M=4000 Block2 run files

The M=4000 calculation is a classical Block2 SU(2)-DMRG run on the canonical
2Fe–2S `(30e,20o)` FCIDUMP pinned in `configuration.json`. It started from the
replay-certified M=2000 `KET_BEST`, copying and fingerprint-checking that state
before use.

The production run finished with status `cycle_converged` after 10 sweeps and
12,924.4 s wall time. The best direct persisted-MPS energy is
`−116.60560651330825 Eh`; the final Ritz energy is `−116.60560710796017 Eh`.
Two consecutive stable cycles ended at sweeps 8 and 10. Peak RSS was 183.3 GiB,
and final discarded weight was `2.75644e−7`. The final M=4000 checkpoint has
not been independently replayed in a fresh process. The complete lightweight
sweep record is in `production_result.json`.

## Useful files

- `configuration.json`: exact Hamiltonian, orbital order, source state, solver,
  core, and threshold metadata.
- `probe_result.json`, `probe_time.txt`: first-sweep resource and checkpoint
  integrity evidence.
- `production_result.json`: terminal status, every sweep's energies, timing,
  discarded weight, cycle checks, and resource summary.
- `production_history.json`: live atomic history retained on the HPC server.
- `run_m4000_production.py`, `replay_one.py`, `finalize_report.py`: workflow
  implementation.
- `environment.txt`, `production_time.txt`, `dmrg_stdout.log`: run provenance
  and logs. Large scratch/checkpoint trees and PID files stay out of Git.

Reproduce the server status with:

```bash
ssh lhc-server 'cd /home/hclau/quantum_chemistry && bash scripts/status_2fe2s_dmrg_m4000.sh'
```
