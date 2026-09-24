# 2Fe–2S Davidson Phase B

Phase B continues the frozen, independently verified Phase-A explicit CI vector using the same canonical CAS(30e,20o) FCIDUMP, the pinned reproduction environment, 64 physical cores, and interleaved memory across the four verified NUMA nodes. It does not run DMRG or quantum hardware jobs, and Phase A is read-only.

The workflow runs max-space-64 continuation in four possible 32-update blocks with checkpoints every eight updates. It evaluates each persisted endpoint, tracks the lowest direct Rayleigh energy, stops at residual `<= 1e-8`, after two consecutive stall candidates, or at the four-block cap. A single 96-update max-space-96 run is considered only after the B64 stall/cap and only when its 470-GiB memory and idle-server gates pass.

The orchestrator is resumable and writes `state.json` atomically. Large CI vectors and checkpoints remain server-side and are excluded from Git. Compact closeout artifacts are `manifest.json`, `trajectory_summary.csv/json`, `best_state.json`, `final_state.json`, `summary.csv/json`, and `report.md`.

Scripts:

- `scripts/run_2fe2s_davidson_phase_b.py`: resumable B64/B96 state machine.
- `scripts/launch_2fe2s_davidson_phase_b_nohup.sh`: pinned environment and launcher entrypoint.
- `scripts/status_2fe2s_davidson_phase_b.sh`: read-only process/resource/progress status.
- `scripts/finalize_2fe2s_davidson_phase_b.py`: fresh-process final verification and report generation.

Status: `bash scripts/status_2fe2s_davidson_phase_b.sh`

Log: `tail -f results/2fe2s_davidson_issue239_reproduction/phase_B/nohup.log`
