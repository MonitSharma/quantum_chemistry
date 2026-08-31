# Reproduce the benchmark records

This page is the reproducibility entry point. Start with the canonical state, then follow the evidence and method links for the programme of interest.

## 1. Validate the repository state

```text
python scripts/certification/validate_project_state.py
python -m pytest -m "not integration and not optional_backend and not expensive"
```

The first command checks Hamiltonian/QAT provenance, particle and spin sectors, external-reference lanes, and programme status mirrors. The second runs the default scientific-infrastructure test set. Integration and optional-backend tests require their explicitly documented environments.

## 2. Select a programme

- [2Fe-2S](../../research/2fe2s/): certified variational full-CAS reference and calibration vector.
- [N2](../../research/n2/): geometry-indexed Hamiltonian provenance and retained-MPS analysis.
- [4Fe-4S](../../research/4fe4s/): larger-system classical baseline work.

## 3. Resolve the claim

Use [`CANONICAL_STATUS.json`](../../results/project_state/CANONICAL_STATUS.json) to identify the current energy, method, variational/convergence state, residual, vector availability, Hamiltonian hash, and evidence path. Do not infer certification from an energy alone.

## 4. Inspect exact evidence

Certified and exploratory artifacts are under [`results/`](../../results/). Code and execution helpers are under [`chemistry/`](../../chemistry/), [`methods/`](../../methods/), and [`scripts/`]. Historical campaigns remain under [`docs/archive/`](../archive/) and `results/historical/`.

Large vectors and server-only scratch data are not required to be committed; their hashes and availability are recorded in the relevant manifests.
