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

## 2. Environment Setup

To isolate the dependencies (which is critical because Qiskit 2.x broke backward compatibility with several quantum libraries), we use a virtual environment.

```bash
# 1. Create a virtual environment
python3 -m venv .venv-qtm

# 2. Activate the environment
source .venv-qtm/bin/activate

# 3. Install core dependencies
pip install -r requirements-qtm.txt
```

### Critical Dependency Notes
The file `requirements-qtm.txt` contains highly specific pins for a reason:
*   `qiskit==1.1.1` or specific pinned versions of `pytket-qiskit`.
*   **DO NOT** blindly upgrade to `qiskit 2.x`. It entirely removes `convert_to_target` and breaks the `ffsim` integration and legacy GPU plugins.

## 3. CUDA-Q Installation (For Local GPU Simulation)

If you plan to run the 28q, 40q, or 56q simulations locally on your GPU, you must install CUDA-Q.

```bash
# Install CUDA-Q explicitly inside the virtual environment
pip install cudaq==0.15.0
```

*Warning:* CUDA-Q 0.15.0 removed the `cudaq.from_qasm()` string loader. Our codebase bypasses this by using a direct AST bridge (`chemistry/sqd/cudaq_bridge.py`), so no downgrade is required!

## 4. QNexus Authentication (For Cloud Hardware)

If you are running the `run_fe2s2_hardware.py` or similar scripts that target the Quantinuum hardware:

1. Request your Nexus credentials from Quantinuum.
2. Login via the CLI:
   ```bash
   qnexus login
   ```
3. Ensure your project has sufficient HQC (Hardware Quantum Credits) before running `run_fe2s2_hardware.py` (which targets Helios-1E and Helios-1SC).
