# Reproduce 4Fe-4S results

1. Read the Hamiltonian identity and sector in [`CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json).
2. Follow the [TrimCI evidence](../../results/full_trimci_coo/qat_4fe4s_k10k/summary.json) for the exploratory estimate.
3. Treat PT2 and unconverged DMRG values as diagnostics, not certificates.
4. Before promoting a result, persist its vector, replay the Rayleigh quotient and residual, and record memory/runtime limits.
