# Solving the Quantum Advantage Tracker (QAT) with S-CORE

This repository contains our reproducible, AI-directed, hardware-native sampling and recovery system for strongly correlated molecules. The primary goal is to target and surpass the benchmarks on the **Quantum Advantage Tracker (QAT)** by simulating exceptionally complex chemical Hamiltonians (like N₂ dissociation and 4Fe-4S clusters).

To do this, we map active spaces to quantum circuits using our custom sparse `Spanning-Ansatz`, sample their ground states, and use our **S-CORE** error recovery policy to reconstruct the correct determinant supports from the quantum noise.

---

## 🏆 Key Benchmark Results

Our dual-pronged execution strategy produced direct comparative results for both classical limits and quantum hardware architectures:

### The Global QAT Context (Why this matters)
Currently on the Quantum Advantage Tracker, **all leading submissions for deep active spaces (like N₂, 2Fe-2S, and 4Fe-4S) are strictly classical limits** (e.g., using HCI or DMRG algorithms). No researcher has successfully submitted a valid quantum hardware run for 2Fe-2S at this active space depth because the physical "topology tax" on most QPU architectures destroys the state. 

Our Quantinuum run detailed below represents an initial hardware pilot at this depth, establishing a path for quantum chemistry to eventually surpass the classical ceilings. Because the S-CORE and Spanning-Ansatz frameworks scale gracefully with system size, this establishes a blueprint for exploring scaling toward the ultimate QAT "holy grail" benchmark: **the massive 4Fe-4S biological cluster**.

### 1. Classical Superiority (The 56-Qubit N₂ Baseline)
To establish the target, we generated a full 56-qubit (14e, 28o) active space Hamiltonian and executed it locally using state-of-the-art classical computing methods (Density Matrix Renormalization Group - DMRG via GPU Tensor Networks).

*   **Our Local GPU Energy:** `-108.961272 Ha`
*   **QAT Leaderboard Targets:** The top quantum hardware score (HI-VQE) is `-108.961229 Ha`. However, the current leading classical HCI submission is `-108.9614962 Ha`.
*   **Verdict:** Our classical baseline successfully beat the top quantum hardware score, though it is `0.2238 mHa` above the leading classical HCI submission. Classical tensor networks and CI methods are currently holding the line on massive active spaces.

### 2. Cross-Platform Architecture Study (The 40-Qubit 2Fe-2S Model)
We executed the exact same 40-Qubit `Spanning-Ansatz` chemistry circuit across two radically different physical architectures to evaluate routing overhead and topology effects.

*   **IBM Quantum (Superconducting Heavy-Hex Topology):**
    *   **Result:** **0% Valid Shots (Total Failure)**
    *   **Why:** IBM's restricted 2D grid forced the compiler to inject over 2,600 SWAP gates, inflating the depth to `3,104`. This completely thermalized the state, preventing our S-CORE algorithm from recovering any chemical signal.
*   **Quantinuum H1/H2 (Trapped-Ion All-To-All Topology):**
    *   **Result:** **8.0% Valid Shots (Hardware Pilot)**
    *   **Why:** Because ions physically move to entangle, the exact same circuit required **0 SWAP gates** (Native depth: `453`). This provided a much cleaner signal, allowing 8% of the shots to pass the parity check, which S-CORE used to pull the energy down to `-116.241 Ha`. (Note: this energy is still significantly above the QAT `-116.605 Ha` target).

*(For the complete numerical breakdown of these hardware executions, see the [HARDWARE_COMPARISON_RESULTS.md](./HARDWARE_COMPARISON_RESULTS.md) report).*

---

## 🗂️ Project Structure & Results

The repository is modularized to separate the chemistry logic, the local GPU simulators, and the final analytical outputs.

*   **`HARDWARE_COMPARISON_RESULTS.md`**: The definitive numerical summary of all physical QPU runs, including depth metrics, post-selection ratios, and S-CORE energy recovery.
*   **`chemistry/`**: The core scientific codebase.
    *   `reduced/`: Scripts and utilities for PySCF CASCI Hamiltonian downfolding and exact local benchmarking.
    *   `sqd/`: The Spanning-Ansatz generation, S-CORE recovery logic, and the `cudaq_bridge` C++ integration.
*   **`scripts/`**: Execution and management scripts.
    *   `runners/`: The main entry points for running the heavy CUDA-Q GPU workflows locally (e.g. `run_n2_56q_gpu.py`).
    *   `hardware/`: The orchestration scripts for pushing HUGR circuits to the cloud hardware (e.g. `eval_quantinuum.py`).
*   **`analysis_*/`**: Output directories containing the frozen NPZ state vectors, PySCF matrices, and tournament results:
    *   `analysis_56q/`: Contains the data matrices for the N₂ baseline.
    *   `analysis_fe2s2/`: Contains the target state arrays for the 40-qubit hardware trials.

---

## 📚 Documentation & Guides

We have organized the core workflows into a numbered progression. Start here to run or reproduce the project:

1.  **[Results and Status](docs/01_RESULTS_AND_STATUS.md)**
    *A deep-dive synthesis of the project's roadmap, the sparse-sampling collapse theorem, and the tournament validation metrics.*
2.  **[Requirements and Setup](docs/02_REQUIREMENTS_AND_SETUP.md)**
    *Crucial instructions on setting up the environment and bypassing modern dependency breaks.*
3.  **[Running Local GPU Simulations (CUDA-Q)](docs/03_RUNNING_LOCAL_GPU_CUDA_Q.md)**
    *How to execute the highly accelerated C++ Matrix Product State tensor networks locally on your NVIDIA GPU.*
4.  **[Running Hardware](docs/04_RUNNING_HELIOS_HARDWARE.md)**
    *How to deploy our validated circuits to the physical QCCD hardware via Nexus.*
