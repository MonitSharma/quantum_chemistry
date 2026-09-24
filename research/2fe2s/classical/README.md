# 2Fe-2S classical lane

This lane contains classical certificates, selected-space methods, and MPS/DMRG
references for the 30-electron, 20-orbital problem. The primary full-CAS result
and its claim boundaries are described in [the research overview](../README.md).

## Block2 DMRG ladder

The M=1000 and M=2000 states are retained on the HPC server; M=2000 completed
cycle convergence and fresh-process replay. The M=4000 trajectory started from
the certified M=2000 `KET_BEST` and finished 10 sweeps with two-cycle
convergence. Read the [DMRG and quantum exploration guide](BLOCK2_DMRG_LADDER.md)
for numerical definitions, terminal results, provenance, and the path from
classical MPS references to SQD/quantum-sampling questions.

Large MPS files and scratch trees are intentionally not committed. Compact
configuration, probe, history snapshots, reports, and replay certificates are
linked from the guide and `results/`.


## Full-space Davidson reference

The separate full-space Davidson Phase A/B record provides an explicit CI-vector benchmark alongside this MPS ladder. Phase B reduced the Phase-A residual about sevenfold, then stopped safely when PySCF found a linearly dependent trial subspace; it did not meet the `1e−8 Ha` residual target. See the [Phase B report](../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md), [trajectory](../figures/davidson_phase_b_progress.png), and [resource plot](../figures/davidson_phase_b_block_resources.png).
