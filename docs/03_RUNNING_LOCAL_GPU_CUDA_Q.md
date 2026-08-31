# Running the CUDA-Q / C++ Engine Locally

While the project generates its Hamiltonians and active spaces in Python (via PySCF and `ffsim`), we execute the dense quantum sampling on the GPU via **NVIDIA's CUDA-Q engine** to save thousands of HQC on the cloud and bypass CPU RAM limits.

## The CUDA-Q AST Bridge

Modern Qiskit (2.x) and PyTKET are currently facing dependency breaks. Additionally, CUDA-Q 0.15 removed the Python string parser for standard QASM.

To bypass this entirely, this project contains a custom **Abstract Syntax Tree (AST) Bridge** located at `chemistry/sqd/cudaq_bridge.py`.

### How it works:
1. `ffsim` generates the fermionic circuit and transpiles it into standard 1q/2q basis gates.
2. Our `qiskit_to_cudaq` parser steps through the `QuantumCircuit.data` nodes.
3. It maps each node directly to the CUDA-Q C++ backend builder API (e.g. `kernel.rx()`, `kernel.cx()`).
4. This results in natively compiled C++ quantum kernels running instantly on your GPU without touching string conversions or QASM parsing!

## Execution Scripts

All execution scripts for the GPU are in `scripts/runners/`.

### 1. The 28-Qubit N₂ Tournament (Statevector)
For the 28-qubit system (CAS 14e, 14o), we run a full exact statevector tournament. 
A 28-qubit statevector requires tracking 268 million amplitudes, requiring `~4.29 GB` of VRAM, which fits perfectly on an RTX 3070.

```bash
# Execute the tournament across various ansatz types
PYTHONUNBUFFERED=1 .venv-qtm/bin/python chemistry/reduced/run_n2_tournament.py \
    --analysis-dir results/historical/root_legacy/analysis/retained_mps_analysis \
    --sizes 28q --out-dir results/historical/root_legacy/analysis/tournament_results_gpu_28q_cudaq --shots 200
```

### 2. The 40-Qubit (2Fe-2S) and 56-Qubit (N₂) Simulations (Matrix Product State)
40 qubits require 17.5 TB, and 56 qubits require 1.1 million TB of RAM for a full statevector.
We run these using the **cuTensorNet** Matrix Product State (MPS) backend built into CUDA-Q.

To prevent exponential scaling during the exact contraction of the highly entangled Spanning Tree ansatz, we cap the bond dimension:
```python
cudaq.set_target("tensornet-mps", max_bond_dimension=256)
```

**Run 40-qubit 2Fe-2S:**
```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python scripts/runners/run_fe2s2_gpu.py
```

**Run 56-qubit N₂:**
```bash
PYTHONUNBUFFERED=1 .venv-qtm/bin/python scripts/runners/run_n2_56q_gpu.py
```

*Note on performance: MPS simulations on dense spanning-trees still require massive SVD truncation sweeps across the 1D tensor chain. Expect these scripts to take 5-15 minutes to sample 200 shots, even on a high-end GPU.*
