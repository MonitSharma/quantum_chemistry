# Quantum architecture review

No quantum execution is authorized. This is a design review only.

The compatible future interface is sample-based: a circuit produces bitstrings, symmetry recovery filters them, and a classical projected Hamiltonian solver diagonalizes the resulting subspace. The current repository can accept a deterministic sample/determinant artifact without requiring a provider connection. Required future metadata are qubit-to-spin-orbital ordering, particle-number and spin recovery, shot count, readout-mitigation policy, circuit depth, and raw-sample hash.

The proposed RA-BSQD interface should keep sampling, recovery, subspace construction, and diagonalization as separate modules. That allows a classical sample source or ML proposal to be tested now, while preserving a clean boundary for a future circuit source. Provider calls, emulator/HQC calls, and physical QPU calls remain zero.

Per-system design ranges and the required 100/250/500/1000 shot ladder are recorded in `results/weekend_budget_sqd/QUANTUM_RESOURCE_ESTIMATES.json`. These are engineering estimates, not measured costs: no provider price/HQC quote has been applied and no circuit has been submitted. The exact future quantum-increment test is: hold the classical COO/TrimCI core fixed, add the recovered quantum residual determinants, and require improvement over a matched classical residual sampler at equal determinant and shot budgets.
