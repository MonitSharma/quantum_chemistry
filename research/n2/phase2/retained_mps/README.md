# Retained N₂ MPS

The completed 3.00 Å `M=2000` run retained a block2 MPS checkpoint on HPC. Its
server-side scratch location and result metadata are recorded in the provenance
audit. The checkpoint must be reopened read-only and independently replayed
before any new production run.

The completed read-only audit produced a 28x28 1-RDM with trace
`13.999999999999952`, an orthonormal natural-orbital basis, and 61,057 CSFs above
the `1e-4` coefficient cutoff, capturing `0.999301290148901` of the enumerated
weight. The live FCIDUMP and configuration hashes match the source result.

The independent energy replay remains `NOT_ESTABLISHED`: the source energy is
retained, but the MPO replay attempt did not finish. It must be completed before
the state is treated as a replay-certified Phase 2 input. Details are in
`results/n2_phase2/retained_mps/3p00/RETAINED_MPS_AUDIT.json`.

The original HPC scratch tree is not modified by this repository audit.
