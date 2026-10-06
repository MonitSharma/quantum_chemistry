# 2Fe-2S retained-MPS orbital diagnostics

All Stage-0 quantities use the replay-certified M=2000 KET_BEST. No DMRG optimization was run. Indices are zero-based canonical FCIDUMP indices.

- Parent FCIDUMP SHA-256: bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
- MPS fingerprint: 482a4140604d5729f112e5b2e166f8c4bb6e3c196674fa3e167a3f2f36741649; replay energy -116.60554090347244 Eh.
- Fiedler site-to-canonical order: [3, 2, 18, 17, 19, 16, 12, 13, 9, 10, 8, 5, 4, 6, 7, 1, 14, 11, 0, 15].
- Pair metric: number_covariance_proxy. Block2 true-MI NPDM attempt failed; retained-state covariance fallback (RuntimeError: Unable to cast Python instance of type <class 'list'> to C++ type '?' (#define PYBIND11_DETAILED_ERROR_MESSAGES or compile in debug mode for details))
- Chemical labels: no verified canonical orbital mapping was located; the candidates are entanglement-selected correlated cores.

| Candidate | Canonical orbitals | Core electrons (alpha,beta) | Doubly occupied environment | Max |n-o| | RMS |n-o| | Environment gate |
|---|---|---:|---|---:|---:|---|
| core10 | [2, 3, 7, 11, 13, 15, 16, 17, 18, 19] | (5,5) | [0, 1, 4, 5, 6, 8, 9, 10, 12, 14] | 0.4129 | 0.2123 | fail |
| core12 | [2, 3, 5, 7, 11, 13, 14, 15, 16, 17, 18, 19] | (7,7) | [0, 1, 4, 6, 8, 9, 10, 12] | 0.2671 | 0.1582 | fail |

| Orbital | n_i | s_i (nats) | Pair importance | Core10 | Core12 |
|---:|---:|---:|---:|:---:|:---:|
| 0 | 1.835803 | 0.567393 | 0.178742 |  |  |
| 1 | 1.810473 | 0.626842 | 0.248156 |  |  |
| 2 | 1.292312 | 1.297529 | 0.596224 | yes | yes |
| 3 | 1.253349 | 1.298039 | 0.622672 | yes | yes |
| 4 | 1.789900 | 0.671678 | 0.208469 |  |  |
| 5 | 1.717082 | 0.814366 | 0.284011 |  | yes |
| 6 | 1.732862 | 0.783753 | 0.314248 |  |  |
| 7 | 1.238654 | 1.320134 | 0.543321 | yes | yes |
| 8 | 1.992482 | 0.049317 | 0.0126652 |  |  |
| 9 | 1.986594 | 0.080450 | 0.0355601 |  |  |
| 10 | 1.874548 | 0.468806 | 0.246787 |  |  |
| 11 | 1.478576 | 1.145430 | 0.467515 | yes | yes |
| 12 | 1.923363 | 0.324726 | 0.174786 |  |  |
| 13 | 1.524233 | 1.096624 | 0.461512 | yes | yes |
| 14 | 1.587119 | 1.015790 | 0.377944 |  | yes |
| 15 | 0.795460 | 1.329841 | 0.801341 | yes | yes |
| 16 | 1.369769 | 1.229297 | 0.583788 | yes | yes |
| 17 | 0.959295 | 1.364793 | 0.673861 | yes | yes |
| 18 | 1.121836 | 1.350582 | 0.692939 | yes | yes |
| 19 | 0.716291 | 1.286931 | 0.72006 | yes | yes |

Figures: single_orbital_entropy.png, canonical_occupations.png, pair_metric_heatmap.png.
