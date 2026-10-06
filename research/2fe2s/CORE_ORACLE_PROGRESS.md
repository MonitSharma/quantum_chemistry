# 2Fe–2S core-oracle result

The zero-HQC classical core-embedding feasibility gate is complete. The final decision is **`NO_GO_CORE_SPLIT`**: both 35-point candidate grids finished, and neither best point reached the HI-VQE energy threshold.

- [Final report with plots, full 70-point CSV, and decision JSON](progress/2026-09-27-final/README.md)
- [All completed point data](progress/2026-09-27-final/completed_points.csv)
- [Machine-readable final decision](progress/2026-09-27-final/decision.json)
- [Capture metadata](progress/2026-09-27-final/snapshot.json)
- [Reproducible plot generator](../../scripts/analysis/plot_2fe2s_core_oracle_progress.py)

No provider, emulator, or quantum hardware was used. The final report records that the core12 external residual was evaluated, while the optional core10 external residual was not run after stopping at the no-go result.
