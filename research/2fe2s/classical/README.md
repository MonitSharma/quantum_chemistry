# 2Fe-2S classical lane

This lane contains classical certificates, selected-space methods, and MPS/DMRG
references for the 30-electron, 20-orbital problem. The primary full-CAS result
and its claim boundaries are described in [the research overview](../README.md).

## Block2 DMRG ladder

The M=1000 and M=2000 states are retained on the HPC server; M=2000 completed
cycle convergence and fresh-process replay. An M=4000 trajectory is currently
running from the certified M=2000 `KET_BEST`; its first-sweep resource probe
passed. Read the [DMRG and quantum exploration guide](BLOCK2_DMRG_LADDER.md)
for numerical definitions, live status commands, provenance, and the path from
classical MPS references to SQD/quantum-sampling questions.

Large MPS files and scratch trees are intentionally not committed. Compact
configuration, probe, history snapshots, reports, and replay certificates are
linked from the guide and `results/`.
