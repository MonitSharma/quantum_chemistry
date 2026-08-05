# BUDGET-SQD determinant discovery for [2Fe-2S]

This repository contains historical S-CORE experiments and the current BUDGET-SQD
determinant-discovery benchmark for strongly correlated molecules. The current
scientific question is whether shallow, number-preserving circuits can add useful
joint determinants under a fixed budget compared with matched classical proposals.
The project does not claim quantum advantage or complete ground-state reconstruction.

The phase-three emulator package is now closed as a reproducible candidate-specific
fixed-budget result: generation 2 has five successful independent 100-shot jobs,
while chemistry-informed design attribution remains unresolved because matched
controls include provider failures. No new emulator or physical jobs are part of
the current closeout; see `results/budget_sqd_2fe2s/FINAL_REPORT.md` and
`results/budget_sqd_2fe2s/NEXT_DECISION.md`.

1. **N₂ Dissociation** (56-Qubit and 16-Qubit Models)
2. **[2Fe-2S] Cluster** (40-Qubit Model)
3. **[4Fe-4S] Biological Cluster** (72-Qubit Scale)

Historical workflows map active spaces to circuits and apply S-CORE. Those results
are preserved as exploratory artifacts and are not interchangeable with the current
matched exact-joint campaign.

The primary solver evaluates exactly the supplied joint determinant set. Cartesian
alpha-times-beta spaces are secondary diagnostics. See
`docs/BUDGET_SQD_2FE2S_METHOD.md` for the frozen protocol and claim boundaries.

---

## 🏆 Key Benchmark Results

Our dual-pronged execution strategy produced direct comparative results for both classical limits and quantum hardware architectures:

### 1. Historical Classical Comparison (The 56-Qubit N₂ Baseline)
To establish the target, we generated a full 56-qubit (14e, 28o) active space Hamiltonian and executed it locally using state-of-the-art classical computing methods (Density Matrix Renormalization Group - DMRG via GPU Tensor Networks).

*   **Our Local GPU Energy:** `-108.961272 Ha`
*   **Leaderboard Targets:** The top quantum hardware score (HI-VQE) is `-108.961229 Ha`. However, the current leading classical HCI submission is `-108.9614962 Ha`.
*   **Historical comparison:** The measured local classical baseline was below the cited HI-VQE energy, but remained `0.2238 mHa` above the leading classical HCI submission. This is historical N₂ evidence, not a BUDGET-SQD quantum-advantage claim.

### 2. Cross-Platform Architecture Study (The 40-Qubit 2Fe-2S Model)
We executed the exact same 40-Qubit `Spanning-Ansatz` chemistry circuit across two radically different physical architectures to evaluate routing overhead and topology effects.

*   **IBM Quantum (Superconducting Heavy-Hex Topology):**
    *   **Result:** **0% Valid Shots (Total Failure)**
    *   **Why:** IBM's restricted 2D grid forced the compiler to inject over 2,600 SWAP gates, inflating the depth to `3,104`. This completely thermalized the state, preventing our S-CORE algorithm from recovering any chemical signal.
*   **Quantinuum H1/H2 (Trapped-Ion All-To-All Topology):**
    *   **Result:** **8.0% Valid Shots (Hardware Pilot)**
    *   **Why:** Because ions physically move to entangle, the exact same circuit required **0 SWAP gates** (Native depth: `453`). This provided a much cleaner signal, allowing 8% of the shots to pass the parity check, which S-CORE used to pull the energy down to `-116.241 Ha`. (Note: this energy is still significantly above the targeted baseline of `-116.605 Ha`).

### 3. Matched Classical Proposals vs Budget-SQD
We have implemented and validated the current local framework for assessing
classical proposal methods (Uniform, HF Singles/Doubles, ASCI and diagnostics
for CCSD) against equal-sized exact-joint spaces ($K$) in the BUDGET-SQD
campaign. The `[Exact Joint]` solver enforces the supplied joint determinant
dimension; this supports a fair local comparison, but does not by itself prove
quantum advantage or physical-hardware superiority.

*(For the complete numerical breakdown of these hardware executions, see the [HARDWARE_COMPARISON_RESULTS.md](./HARDWARE_COMPARISON_RESULTS.md) report).*

---

## 🗂️ Project Structure & Results

The repository is modularized to separate the chemistry logic, the local simulators, and the final analytical outputs.

### Analysis & Results Folders
- **`analysis_56q/`**: Contains the data matrices for the N₂ baseline.
- **`analysis_fe2s2/`**: Contains the target state arrays for the 40-qubit 2Fe-2S hardware trials.
- **`analysis_fe4s4/`**: Scaling limits and preliminary bounds for the massive 72-qubit [4Fe-4S] cluster.
- **`results/`**: Output data traces and benchmark metrics from our S-CORE runs.
- **`HARDWARE_COMPARISON_RESULTS.md`**: The definitive numerical summary of all physical QPU runs, including depth metrics, post-selection ratios, and S-CORE energy recovery.

### Codebase Folders
- **`chemistry/`**: The core scientific codebase.
  - `reduced/`: Scripts and utilities for PySCF CASCI Hamiltonian downfolding and exact local benchmarking.
  - `sqd/`: The Spanning-Ansatz generation, S-CORE recovery logic, and the `cudaq_bridge` C++ integration.
  - `budget_sqd/`: The latest scientific effort comparing equivalent sized classical vs quantum generative sub-spaces (incorporating strictly verified joint solver spaces).
- **`scripts/`**: Execution and management scripts.
  - `runners/`: The main entry points for running the heavy CUDA-Q workflows locally.
  - `hardware/`: The orchestration scripts for pushing HUGR circuits to cloud hardware.
- **`tests/`**: Suite of invariants and integration testing (e.g. `test_validation.py` for subspace monotonicity and exact joint-solver dimensions).

---

## 📚 Documentation & Guides

We have organized the core workflows into a numbered progression. Start here to run or reproduce the project:

1.  **[Results and Status](docs/01_RESULTS_AND_STATUS.md)**
    *A deep-dive synthesis of the project's roadmap, the sparse-sampling collapse theorem, and the validation metrics.*
2.  **[Requirements and Setup](docs/02_REQUIREMENTS_AND_SETUP.md)**
    *Crucial instructions on setting up the environment and bypassing modern dependency breaks.*
3.  **[Running Local GPU Simulations (CUDA-Q)](docs/03_RUNNING_LOCAL_GPU_CUDA_Q.md)**
    *How to execute the highly accelerated C++ Matrix Product State tensor networks locally on an NVIDIA GPU.*
4.  **[Running Hardware](docs/04_RUNNING_HELIOS_HARDWARE.md)**
    *How to deploy our validated circuits to the physical QCCD hardware via Nexus.*
