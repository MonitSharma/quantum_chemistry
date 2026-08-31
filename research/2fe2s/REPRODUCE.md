# Reproduce 2Fe-2S results

1. Read [`CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json) for the live Hamiltonian hash and sector.
2. Read the [closeout manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json) and [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json).
3. Run the repository checks:

```text
python scripts/certification/validate_project_state.py
python -m pytest -q tests/test_2fe2s_fci_metadata.py tests/test_project_state.py
```

The durable CI vector is server-side because of its size. Reproduction requires the vector path recorded by the certificate, its SHA-256, the matching FCIDUMP/QAT hash, and an independent Hamiltonian-action replay. Do not substitute a different geometry, basis, or sector.
