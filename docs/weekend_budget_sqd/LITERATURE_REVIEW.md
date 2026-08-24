# Weekend SQD discovery literature review

This review is a mechanism and reproducibility screen, not a claim that a paper result has been reproduced. Exact URLs, system sizes, variational status, and compatibility notes are in `results/weekend_budget_sqd/LITERATURE_MATRIX.json`.

## Findings

TrimCI is the strongest immediate classical candidate for 4Fe4S. COO is a follow-on orbital-optimization layer intended to compact sparse-CI representations. An early audit did not identify a usable public implementation; later work verified and installed the official `hao-zhang-quantum/TrimCI` repository at pinned commit `438dafd51c1680a67cdcf85f2dd96497e004540a`. The bounded supplied-reference reproduction missed by about 404.6 mHa and is therefore `REPRODUCTION_FAILED / NOT VALIDATED_AGAINST_SUPPLIED_REFERENCE`.

The weekend artifacts named COO K10k/K50k are bounded TrimCI Phase-0 plus orbital-optimization pilots. They are not full three-phase COO reproductions because the runner disables Phase 1 and Phase 2.

ph-AFQMC-SQD is useful as a diagnostic cross-check but is not a guaranteed variational upper bound. ML and generative lanes remain proposals. No QPU, emulator, provider, or HQC execution is authorized.

The QSCI architecture remains a future design: quantum samples would select a fixed, symmetry-recovered classical subspace, while the projected diagonalization remains classical. Duplicate suppression and an explicit classical diagonalization budget are mandatory.

## Primary sources

- [From Random Determinants to the Ground State (TrimCI)](https://arxiv.org/abs/2511.14734)
- [Absorbing Many-Body Correlations into Core-Optimized Orbitals (COO)](https://arxiv.org/abs/2605.22977)
- [Enhancing the accuracy and efficiency of SQD with ph-AFQMC](https://arxiv.org/abs/2503.05967)
- [Quantum Package 2.0](https://arxiv.org/abs/1902.08154)
- [Quantum-Selected Configuration Interaction](https://arxiv.org/abs/2302.11320)
