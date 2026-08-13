# B5 target-support gap report

This report records the evidence gap that motivated the zero-HQC B5 correlated-sampler screen. It is intentionally diagnostic: it does not certify a QAT result and it does not authorize emulator or physical execution.

## Frozen baseline

The canonical system is `2fe_2s_30e_20o`, with FCIDUMP SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
The B4 target proxy is the top 1,000 non-HF determinants from an independent
PySCF selected-CI state. The proxy contains 50 rank-1, 501 rank-2, 250 rank-3,
and 199 rank-4 determinants; 856 of the 1,000 have both alpha and beta
occupations changed relative to HF.

Across the five frozen historical physical streams, only 14 unique proxy
determinants were observed: 13 rank-1 and one rank-2. No rank-3, rank-4, or
mixed-spin proxy determinant was observed. This establishes a support limitation
of the historical streams, not a causal explanation for it.

Evidence: [B4 target manifold](../results/qat_phase_b4_2fe2s/target_manifold.json)
and [B4 campaign report](BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md).

## Reference-state status

The available classical artifacts are not interchangeable:

| Source | Status | Use in B5 |
| --- | --- | --- |
| Dice SHCI, 1,573,366 determinants | Energy-only; no coefficient export | Calibration energy only |
| block2 DMRG smoke MPS, bond dimensions 250/500 | Partial and non-converged; RDM/CSF diagnostics exported | Correlation-structure diagnostic only |
| PySCF direct-FCI diagnostic | Reports `converged=false` | Provenance/RDM context only |
| Davidson full vector and public 512-support export | Full vector not local; public 512-support table is available from the verified reproduction | Use the 512-support table as a partial target-support reference, not as the full coefficient vector |

The extracted DMRG CSF labels are SU(2) local-state labels rather than binary
alpha/beta occupation strings. Consequently, the B5 correlation diagnostic
does not claim spin-resolved excitation-rank distributions from that export.

Evidence: [reference inventory](../results/qat_phase_b5_2fe2s/reference/REFERENCE_INVENTORY.json),
[DMRG extraction](../results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json),
and [partial correlation diagnostic](../results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json).

The public Davidson-derived support is now imported and independently hash-checked
at [top512_support_rediagonalized.csv](../results/qat_phase_b5_2fe2s/davidson/top512_support_rediagonalized.csv).
It contains 512 unique determinants and has a re-diagonalized coefficient norm of
one within that support. In this representation, 504 determinants are rank 4 and
8 are rank 3 relative to the repository HF determinant; the corresponding
re-diagonalized support weight is 98.486% rank 4 and 99.731% mixed-spin. There is
no overlap with the B4 selected-CI proxy, which is evidence that the two artifacts
must remain separate rather than being pooled into one coefficient-mass estimate.
The full Davidson vector remains unavailable locally, so these values describe the
public 512-support state and not the full-space Davidson coefficient distribution.

## B5 response

B5 therefore tests a sparse, number-preserving G–J–G sampler whose Jastrow
layer includes explicit same-spin and cross-spin `n_p n_q` interactions. The
local screen must report sector validity, target hits, mixed-spin support,
coefficient-mass proxy, recovered energies, and resource counts before any
provider call is considered.

The current state remains `REFERENCE_INCOMPLETE` until the correlated screen,
the Davidson-source audit, and the local recovery/control comparison are
complete. A successful local screen would justify only a bounded emulator
costing request; it would not establish quantum advantage or chemistry-design
causality.
