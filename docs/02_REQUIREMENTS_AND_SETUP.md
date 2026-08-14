# Requirements and Environment Setup

This project uses a hybrid execution model. Classical Hamiltonian generation and pre-processing are executed via Python, while the heavy quantum simulation is offloaded either to the **Quantinuum QNexus/Helios** platform (in the cloud) or **NVIDIA CUDA-Q** (locally).

## 1. System Requirements

### Hardware
*   **CPU:** Multi-core x86_64 CPU for PySCF classical processing.
*   **RAM:** 16GB minimum (32GB+ recommended for classical CASCI generation).
*   **GPU (Optional but highly recommended):** NVIDIA RTX series (e.g. RTX 3070 8GB or higher).
    *   *Note: Without a GPU, simulating more than 16 qubits is extremely slow.*

### Software
*   **OS:** Windows 10/11 with WSL2 (Ubuntu 22.04+ recommended) or Native Linux.
*   **Python:** 3.11+
*   **CUDA Toolkit:** v12.x (if using local GPU simulation).

## 2. Environment Setup (WSL2 path used for BUDGET-SQD)

To isolate the dependencies (which is critical because Qiskit 2.x broke backward compatibility with several quantum libraries), we use a virtual environment.

```bash
# From the WSL shell, change to the Windows checkout mounted under /mnt/c.
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge

# 1. Create a virtual environment (or reuse the checked-out .venv-qtm)
python3.11 -m venv .venv-qtm

# 2. Activate the environment
source .venv-qtm/bin/activate

# 3. Install the tested core stack and WSL2 CUDA add-ons (Linux/WSL only)
#    requirements-gpu-wsl.txt includes requirements-qtm.txt.
pip install -r requirements-gpu-wsl.txt

# 4. Verify CUDA passthrough and the scientific stack
python scripts/validation/check_wsl_cuda.py
python scripts/validation/check_wsl_cudaq.py
python -m pytest -q
```

### Critical Dependency Notes
The file `requirements-qtm.txt` contains a tested stack for this checkout. The
current WSL environment has NumPy/SciPy/PySCF/qiskit-addon-sqd/CUDA-Q/CuPy and
pytket-quantinuum. Qiskit-Aer 0.17.2 is not compatible with the installed Qiskit
2.5 provider API; BUDGET-SQD therefore uses direct pytket circuits and its own
fixed-sector local sampler instead of silently claiming Aer results. Run the
integration tests separately with `python -m pytest -m integration`.

The CUDA-Q check selects the `nvidia` target for a tiny GPU kernel. The frozen
BUDGET-SQD discovery pool can be sampled locally with CUDA-Q/cuTensorNet using:

```bash
PYTHONUNBUFFERED=1 python scripts/validation/run_cudaq_local_sampling.py --shots 10
```

This writes `results/budget_sqd_2fe2s/cudaq_local_sampling.json` and remains a
local, non-submitting experiment.

Keep this environment dedicated to CUDA-Q 0.15.0. Do not add the optional
`qiskit-aer-gpu` package to the same environment: it selects a different
cuQuantum component set. The BUDGET-SQD path uses direct CUDA-Q and CuPy, and
`python -m pip check` should report no broken requirements after installation.

## 3. CUDA-Q Installation (For Local GPU Simulation)

If you plan to run the 28q, 40q, or 56q simulations locally on your GPU, you must install CUDA-Q.

```bash
# The GPU add-on lock already installs CUDA-Q and CuPy.
pip install -r requirements-gpu-wsl.txt
```

*Warning:* CUDA-Q 0.15.0 removed the `cudaq.from_qasm()` string loader. Our codebase bypasses this by using a direct AST bridge (`chemistry/sqd/cudaq_bridge.py`), so no downgrade is required!

## 4. QNexus Authentication (For Cloud Hardware)

If you are running the `run_fe2s2_hardware.py` or similar scripts that target the Quantinuum hardware:

1. Request your Nexus credentials from Quantinuum.
2. Login via the CLI:
   ```bash
   qnexus login
   ```
3. Ensure your project has sufficient HQC (Hardware Quantum Credits) before running `run_fe2s2_hardware.py` (which targets Helios-1 for execution; Helios-1SC is used for costing and syntax checks).
