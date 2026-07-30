# Future Plan: C++ CUDA-Q Rewrite

## Objective
The current Python-based `qiskit` / `pytket` implementation for quantum circuit generation and simulation is extremely flexible, but hits severe performance bottlenecks when running exact statevector emulation for large active spaces (e.g., $28$-qubit $N_2$ tournament scaling tests). 

To massively accelerate local simulation and debugging, we will rewrite the core ansatz generation and simulation pipeline into **C++ using NVIDIA's CUDA-Q**.

## Motivation
1. **Performance**: A native C++ implementation avoids the Python Global Interpreter Lock (GIL) and serialization overhead.
2. **GPU Native**: CUDA-Q compiles quantum kernels directly to GPU-executable code. We can seamlessly map massive $28$-qubit statevectors (which require $\approx 4.29$ GB of RAM) directly into the VRAM of an RTX 3070, executing in seconds what currently takes the CPU nearly an hour.
3. **Memory Management**: Direct control over matrix allocation and tensor contractions during S-CORE iterations.

## Implementation Steps

### 1. FCIDUMP Parser Rewrite
- The current Python logic dynamically reads integral values from FCIDUMP files to build the Hamiltonian. 
- **Action**: Write a C++ FCIDUMP parser to load the 1-electron and 2-electron tensors directly into optimized C++ arrays or `cuTENSOR` structures.

### 2. C++ Ansatz Generator (LUCJ / Spanning Tree)
- The existing `chemistry/sqd/lucj.py` translates integrals into paired rotations and builds a Qiskit `QuantumCircuit`.
- **Action**: Implement the `Spanning-Ansatz` and `LUCJ` logic in C++. Use CUDA-Q's `cudaq::builder` or direct kernel expressions to dynamically construct the parameterized quantum operations natively.

### 3. Emulation and S-CORE Translation
- Replace `qiskit.AerBackend` with the `cudaq::sample` or `cudaq::observe` API.
- Re-implement the S-CORE recovery logic (which applies iterative projector functions) using native C++ linear algebra routines, accelerating it via `cuBLAS` and `cuSOLVER`.

## Phased Rollout
1. **Phase 1 (Validation)**: Maintain the Python stack for the upcoming Helios hardware submissions, as it is fully tested and integrates cleanly with Quantinuum's Nexus API.
2. **Phase 2 (Prototyping)**: Write the C++ CUDA-Q implementation strictly for local validation (e.g., repeating the $N_2$ multi-seed tournament on GPU).
3. **Phase 3 (Integration)**: If the C++ simulation matches the Python outputs identically, promote the C++ implementation to be the primary engine for all future large-molecule local scaling tests.
