# Retained N₂ MPS

The completed 3.00 Å `M=2000` run retained a block2 MPS checkpoint on HPC. Its
server-side scratch location and result metadata are recorded in the provenance
audit. The checkpoint must be reopened read-only and independently replayed
before any new production run.

The completed read-only audit produced a 28x28 1-RDM with trace
`13.999999999999952`, an orthonormal natural-orbital basis, and 61,057 CSFs above
the `1e-4` coefficient cutoff, capturing `0.999301290148901` of the enumerated
weight. The live FCIDUMP and configuration hashes match the source result.

The checkpoint can be loaded and its energy evaluated after reconstructing the recorded
Fiedler ordering, live integrals, and core energy. It gives
`-108.96144766622879 Ha`, versus `-108.96145686763388 Ha` in the source result,
a difference of `9.2014e-6 Ha`, which exceeds the `1e-8 Ha` replay tolerance.
The energy-match gate therefore fails and this checkpoint is not promotable as
a reproduction of the source energy. The discrepancy is retained for follow-up
rather than hidden. Details are in
`results/n2_phase2/retained_mps/3p00/RETAINED_MPS_AUDIT.json`.

The original HPC scratch tree is not modified by this repository audit.
