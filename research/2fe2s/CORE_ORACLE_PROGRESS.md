# 2Fe–2S core-oracle progress

The zero-HQC classical core-embedding gate is underway. This index points to the latest dated progress snapshot; it is separate from the final decision record and will be superseded by a complete Stage-1 report when the n=1,000 oracle grid, independent residual checks, and decision gate finish.

- [2026-09-26 detailed progress snapshot](progress/2026-09-26/README.md)
- [Snapshot data (CSV)](progress/2026-09-26/completed_points.csv)
- [Snapshot metadata (JSON)](progress/2026-09-26/snapshot.json)
- [Reproducible plot generator](../../scripts/analysis/plot_2fe2s_core_oracle_progress.py)

At the snapshot cutoff, 64/70 selected-space points were complete (32 per core). The best completed energies remained 167.956 mEh (core10) and 175.108 mEh (core12) above HI-VQE, so there was no gate decision yet. The jobs are zero-HQC, detached with `nohup`, and remain on the server.
