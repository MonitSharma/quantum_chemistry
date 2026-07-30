# Quantinuum Chemistry Challenge: Helios S-CORE

This repository contains our reproducible, AI-directed, Helios-native sampling and recovery system for strongly correlated molecules. The primary goal is to map complex chemical Hamiltonians (like N₂ and 2Fe-2S) to quantum circuits, sample their ground states, and use our **S-CORE** error recovery policy to reconstruct the correct determinant supports.

## 🚀 Key Achievements

- **Spanning-Ansatz Dominance:** We mathematically verified that our sparse `Spanning-Ansatz` vastly outperforms traditional dense LUCJ architectures in delaying sparse-sampling collapse for large determinant volumes.
- **Hardware-Proven Recovery:** The 16-qubit N₂ problem executed on Quantinuum's physical emulators proved that our S-CORE recovery logic can reduce a 55.2% noisy particle-valid signal down to an astonishing **9.348 mHa error**.
- **CUDA-Q GPU Acceleration:** We successfully ported the entire execution stack to **CUDA-Q 0.15** via a custom AST bridging architecture.
  - The 28-qubit N₂ exact statevector tournament executed entirely locally on an RTX 3070 in < 3 minutes.
  - The massive 40-qubit (2Fe-2S) and 56-qubit (N₂) workloads scale up via the `cuTensorNet` Matrix Product State backend.

## 📚 Documentation & Guides

We have completely overhauled the project documentation into a clean, numbered progression. Start here:

1. **[Results and Status](docs/01_RESULTS_AND_STATUS.md)**  
   *A synthesis of the project's roadmap, what has been completed, what worked, and what failed.*

2. **[Requirements and Setup](docs/02_REQUIREMENTS_AND_SETUP.md)**  
   *Crucial instructions on setting up the `wsl` environment and avoiding the Qiskit 2.x dependency breaks.*

3. **[Running Local GPU Simulations (CUDA-Q)](docs/03_RUNNING_LOCAL_GPU_CUDA_Q.md)**  
   *How to execute the highly accelerated C++ tensor networks locally on your NVIDIA GPU without burning cloud credits.*

4. **[Running Helios Hardware (QNexus)](docs/04_RUNNING_HELIOS_HARDWARE.md)**  
   *How to deploy our frozen Guppy circuits to the physical Quantinuum Helios trapped-ion hardware.*

## 🗂️ Project Structure

- `chemistry/`: The core scientific codebase.
  - `reduced/`: Scripts and utilities for PySCF CASCI Hamiltonian downfolding and exact benchmarking.
  - `sqd/`: The Spanning Ansatz generation, S-CORE recovery logic, and the `cudaq_bridge` C++ integration.
- `docs/`: Numbered documentation and historical archives (`docs/archive`).
- `scripts/`: Execution and management scripts.
  - `runners/`: The main entry points for running the GPU workflows (e.g. `run_fe2s2_gpu.py`).
  - `hardware/`: The main entry points for pushing HUGR to QNexus (e.g. `run_fe2s2_hardware.py`).
  - `utils/`: Ad-hoc Python scripts for checking job status, downloading NPZ payloads, and verifying manifests.
- `analysis_*`: Output directories containing the frozen NPZ states, QPY circuits, and QNexus cost validations.

## Workflow Integration
For a detailed look at the codebase history, check out the [historical roadmap archive](docs/archive/GRAND_PROJECT_ROADMAP.md) which contains every step of the early campaign.
