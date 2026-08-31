# Methods

This is the method-family navigation layer. It classifies the scientific approaches without moving or rewriting the existing implementation paths.

| Family | Purpose | Current implementation locations |
|---|---|---|
| [FCI](fci/README.md) | Matrix-free exact-space diagonalization and Rayleigh replay | `chemistry/validate/`, `results/2fe2s_classical_closeout/` |
| [DMRG](dmrg/README.md) | MPS/DMRG energy and representation diagnostics | `chemistry/validate/`, `scripts/hardware/`, `scripts/overnight/` |
| [Selected CI](selected_ci/README.md) | HCI, SHCI, TrimCI, ASCI, and selected-space solvers | `chemistry/budget_sqd/`, `scripts/full_trimci_coo/` |
| [Orbital optimization](orbital_optimization/README.md) | Orbital-optimized compact selected spaces | `chemistry/fe2s2/`, `scripts/full_trimci_coo/` |
| [SQD](sqd/README.md) | Sampled quantum/subspace diagonalization workflows | `chemistry/sqd/`, `chemistry/auto_sqd/`, `scripts/hardware/` |
| [Residual SQD](residual_sqd/README.md) | Residual-driven proposal and recovery studies | `chemistry/budget_sqd/`, `scripts/residual_phase2/`, `scripts/quantum_residual/` |
| [ML selection](ml_selection/README.md) | Learned determinant proposals and transfer tests | `scripts/ml_proposal/`, `chemistry/screening/` |

See the [repository methods and scripts map](../docs/repository/METHODS_AND_SCRIPTS_MAP.md) for the complete classification and the deferred move plan.

Result claims use the controlled vocabulary in [SCIENTIFIC_LABELS.md](../docs/repository/SCIENTIFIC_LABELS.md).
