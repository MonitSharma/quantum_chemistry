# K=1000 projected solver remediation amendment

The scientific determinant spaces, Hamiltonian, tolerances and metrics are unchanged. Only the exact numerical backend used to construct and diagonalize the projected Hamiltonian is being replaced after the original matrix-free implementation failed its resource gate.

The prior K=1000 `PREFLIGHT_HOLD` evidence is preserved and remains valid. This amendment authorizes backend equivalence benchmarks and a new numerical resource preflight only; it does not authorize the frozen K=1000 science panel, oracle access, hardware/provider execution, or HPC/server execution.

Before solver changes, source hashes and the exact-equivalence thresholds were frozen in the JSON record. Candidate backends are the historical matrix-free operator on safe references, Numba dense build plus dense eigensolve, Numba dense build converted to CSR plus `eigsh`, and connected sparse build plus `eigsh`. Only a backend passing the declared energy and residual gates can be used for the remediation preflight.
