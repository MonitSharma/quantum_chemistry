# Reproduce N2 results

1. Read the geometry hashes in [`CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json).
2. Use [`HAMILTONIAN_MANIFEST.json`](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json) to select the exact FCIDUMP instance.
3. Match `(Nalpha,Nbeta)=(7,7)` and record geometry, basis, active space, and method in every output.
4. Run `python scripts/certification/validate_project_state.py` before promoting a result.

The current 3.00 A result is exploratory and must not be presented as a certified family-wide curve.
