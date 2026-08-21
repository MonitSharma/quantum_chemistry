# Weekend SQD discovery literature review

This review is a mechanism and reproducibility screen, not a claim that a paper result has been reproduced. Exact URLs, system sizes, variational status, and compatibility notes are in `results/weekend_budget_sqd/LITERATURE_MATRIX.json`.

## Findings

TrimCI is the strongest immediate classical candidate for 4Fe4S: the paper describes iterative determinant expansion and trimming, with a reported 4Fe4S energy near −326.9127 Eh at roughly 1.3×10^4 determinants. COO is a follow-on orbital-optimization layer intended to compact the sparse-CI representation. Neither paper yielded a verified public implementation during this audit, so reproduction is gated on obtaining code or an author-supplied artifact; no blind reimplementation is promoted as TrimCI/COO.

ph-AFQMC-SQD is useful as a cross-check because it addresses sampled subspaces and reports nonvariational energies/error estimates. It is explicitly diagnostic here: it cannot be used as the final variational winner or as evidence of a guaranteed upper bound.

The ML lane is promising but immature for this repository. RCI uses a Transformer-based pairwise ranking objective for determinant selection; PIGen-SQD combines physics-informed pruning with generative sampling. Both are proposal mechanisms only until a deterministic, seed-controlled, exact-Hamiltonian pilot demonstrates that the selected subspace improves energy at fixed determinant budget.

The practical conclusion is to prioritize an auditable TrimCI/COO artifact search and a bounded 4Fe4S pilot, while using current-repository selected-CI/DMRG tooling only as clearly labelled control measurements. No QPU, emulator, provider, or HQC execution is authorized.

The QSCI literature reinforces the architecture choice: quantum samples should select a fixed, symmetry-recovered classical subspace, while the variational diagonalization remains classical. Recent independent audits also make duplicate suppression and an explicit classical diagonalization budget mandatory; a larger uncontrolled subspace cannot be counted as quantum advantage. Chemically motivated preselection is a promising future residual interface, but it has not been executed here.

## Primary sources

- [From Random Determinants to the Ground State (TrimCI)](https://arxiv.org/abs/2511.14734)
- [Absorbing Many-Body Correlations into Core-Optimized Orbitals (COO)](https://arxiv.org/abs/2605.22977)
- [Enhancing the accuracy and efficiency of SQD with ph-AFQMC](https://arxiv.org/abs/2503.05967)
- [Auxiliary-field QMC with quantum selected configuration interaction](https://arxiv.org/abs/2502.21081)
- [Learning to Rank for Selected Configuration Interaction](https://arxiv.org/abs/2605.10348)
- [Physics Informed Generative ML for accelerated quantum-centric supercomputing (PIGen-SQD)](https://arxiv.org/abs/2512.06858)
- [Quantum Package 2.0](https://arxiv.org/abs/1902.08154), a mature open-source selected-CI control implementation
- [Quantum-Selected Configuration Interaction](https://arxiv.org/abs/2302.11320)
- [Exposing a Fatal Flaw in Sample-based Quantum Diagonalization Methods](https://arxiv.org/abs/2501.07231)
- [QSCI-CMP](https://arxiv.org/abs/2608.05766)
