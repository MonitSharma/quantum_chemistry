# 2Fe–2S QAT issue #239 Davidson reproduction

This isolated result area reproduces the QAT issue #239 CAS(30e,20o),
`direct_spin1`, `(Nalpha,Nbeta)=(15,15)` Davidson Ritz calculation with the
canonical `bd6ef317…` FCIDUMP. Phase A is the four published stages (110/2/16/160
updates); Phase B is a separately gated, optional continuation and is never
started by the Phase A runner.

The upstream source is checked out separately at
`/home/hclau/quantum_chem/reference/2fe2s-variational-benchmark`. Its pinned
commit is recorded in `reference_provenance.json`. No license file was present
in that checkout; upstream scripts are executed in place and are not copied into
this repository. A dedicated Python 3.12 environment contains the exact published package pins;
the project .venv remains unchanged. The local Stage A driver preserves PySCF's default deterministic
initial guess and solver settings while adding atomic checkpoints every eight
Davidson updates. A resumed Stage A starts a fresh Davidson subspace from its
latest saved Ritz vector; the manifest records whether that recovery path was used.

Large `.npy` vectors/checkpoints and scratch stay on the server and are ignored
by Git. Compact manifests, the final root-level JSON/CSV/Markdown summaries, and the
independent verification JSON are suitable for version control. Runtime stage
workdirs and logs are ignored. See `execution_manifest.json` and `preflight.json`.

Phase B must be explicitly launched later using
`scripts/run_2fe2s_davidson_phase_b_block.sh` and its acknowledgement variable;
the Phase A runner never invokes it.
