# Reproduce 2Fe-2S results

1. Read [`CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json) for the live Hamiltonian hash and sector.
2. Read the [closeout manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json) and [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json).
3. Run the repository checks:

```text
python scripts/certification/validate_project_state.py
python -m pytest -q tests/test_2fe2s_fci_metadata.py tests/test_project_state.py
```

The durable CI vector is server-side because of its size. Reproduction requires the vector path recorded by the certificate, its SHA-256, the matching FCIDUMP/QAT hash, and an independent Hamiltonian-action replay. Do not substitute a different geometry, basis, or sector.


## Block2 MPS ladder and completed M=4000 run

The large checkpoints stay on the HPC server and are not part of the Git
checkout. To inspect the current run without starting or modifying a calculation:

```bash
ssh lhc-server 'cd /home/hclau/quantum_chemistry && bash scripts/status_2fe2s_dmrg_m4000.sh'
```

Use the [Block2 ladder guide](classical/BLOCK2_DMRG_LADDER.md) and
`results/2fe2s_dmrg_m4000_production/production_result.json` for the pinned
Hamiltonian hash, ordering, source checkpoint, resource probe, and terminal
sweep data. `progress_snapshot.json` is the immutable terminal snapshot; the
server's `production_history.json` remains available for operational details.
The FCI and DMRG FCIDUMP hashes differ only by line-ending serialization, as
documented in the [reconciliation record](../../results/2fe2s_hamiltonian_reconciliation/README.md).
