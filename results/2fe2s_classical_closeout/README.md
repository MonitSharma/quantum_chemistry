# 2Fe-2S classical closeout

This directory is reserved for the durable evidence package produced by the
checkpoint-preserving FCI closeout run.

## Frozen production input

- Execution source SHA: `a451077d8e5ce9af442d3cd7746259098ba90f78`
- Hamiltonian: `2fe_2s_30e_20o.fcidump`
- FCIDUMP SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Sector: `NORB=20`, `NELEC=30`, `MS2=0`, `(Nalpha,Nbeta)=(15,15)`
- Determinant count: `240,374,016`

## Production configuration

- Solver: PySCF `direct_spin0`
- Davidson `max_space`: 14
- Davidson `max_cycle`: 500
- `pspace_size`: 1000
- Vector checkpointing: enabled
- Periodic checkpoint interval: 1800 seconds
- Threads: 18 physical CPU threads
- NUMA binding: node 3 CPU/memory binding
- PySCF memory limit: 90,000 MB
- Scratch: `/tmp/hclau-2fe2s-a451077`
- Provider, emulator, and physical HQC usage: zero

The multi-gigabyte CI vector is not committed to Git. Its durable path, shape,
dtype, size, and SHA-256 must be recorded in `FCI_VECTOR_MANIFEST.json` after
the run completes.

## Expected package

The completed package should contain the execution manifest, environment
record, Hamiltonian certificate, vector manifest, Rayleigh certificate,
residual certificate, RDM certificate, DMRG cross-check, resource accounting,
claim ledger, checksums, logs, and a human-review QAT issue body.

Until those artifacts exist and pass their gates, the result remains
`STRONG_RESULT_PENDING_CERTIFICATION`.

