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

Phase B is an optional standalone workflow; the Phase A runner never invokes it. The completed Phase B continuation and verified safe-stop outcome are documented in `phase_B/report.md`.


## Phase B closeout

Phase B continued from the frozen Phase-A vector. Its best saved vector was independently verified and lowered the direct Rayleigh energy by only 0.0025 nEh while reducing the residual by about 7×. The run safely stopped after PySCF reported a linearly dependent Davidson trial subspace; the 1e-8 Eh residual target was not reached and conditional max_space=96 was not eligible. See [`phase_B/report.md`](phase_B/report.md) and the compact records in that directory. Phase-A artifacts remain unchanged.
