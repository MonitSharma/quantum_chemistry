# BUDGET-SQD [2Fe-2S] Worklog

- [x] Initial repository/history/data inspection and baseline test capture (2026-08-03).
- [x] Created dedicated branch `codex/budget-sqd-2fe2s-completion`.
- [x] Added portable determinant validation and Windows/WSL resource accounting.
- [x] Added eight-candidate circuit-pool manifest generator and non-submitting Helios preflight.
- [x] Added exact-joint augmentation helper with frozen duplicate policy.
- [x] Complete WSL/CUDA-backed numerical validation and classical E(K) campaign (20 seeds; CUDA device recorded, CPU exact-joint solver used).
- [x] Complete protocol/system manifests and plots.
- [x] Complete optional-backend status, CI tests, documentation, and final report.
- [ ] Commit logical stages; do not push and do not submit jobs.

Execution note: the Windows interpreter lacks the scientific stack. The repository's
WSL environment `.venv-qtm` has NumPy/SciPy/PySCF/qiskit-addon-sqd/CUDA-Q/CuPy and
must be used for the benchmark commands.
