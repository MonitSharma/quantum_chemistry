# HPC campaign report

The current-QAT FCIDUMPs were transferred to `~/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/` and all remote hashes match `HAMILTONIAN_MANIFEST.json`. The HPC repository is on branch `research/weekend-budget-sqd-discovery` at commit `ae74b4ddab8796e5125aa10e12870bb2b43ee9c3`.

The initial 2Fe2S DMRG smoke control was attempted with one worker and smoke bond dimensions. It was blocked before execution because the server system Python has no `numpy`; the local retry was blocked because `pyblock2` is not installed. The failure is recorded in `results/weekend_budget_sqd/dmrg_smoke_2fe/dmrg_benchmark_summary.json`. No partial energy is reported.

The server has an unrelated P11 recovery process; it was inspected and left untouched. No weekend process, provider call, emulator/HQC call, or physical QPU call was started.
