# HPC campaign report

The current-QAT FCIDUMPs were transferred to `~/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/` and the remote hashes match `HAMILTONIAN_MANIFEST.json`. The final packaging branch is `research/weekend-budget-sqd-discovery` at `6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3`; earlier execution and packaging commits remain in immutable history.

Chronology is material: the early DMRG smoke was blocked by missing system dependencies; an isolated TrimCI environment was later configured; bounded TrimCI Phase-0 and orbital-optimization pilots then executed; and the final result archive was produced. An unrelated P11 recovery process was inspected and left untouched. No provider, emulator/HQC, or physical QPU call was made.

The DMRG smoke failure is recorded in `results/weekend_budget_sqd/dmrg_smoke_2fe/dmrg_benchmark_summary.json`. The bounded pilots are historical results, not an authorization for a new campaign.
