# Quantum architecture review

No quantum execution is authorized. This is a design review only.

The compatible future interface is sample-based: a circuit produces bitstrings, symmetry recovery filters them, and a classical projected Hamiltonian solver diagonalizes the resulting subspace. The current repository can accept a deterministic sample/determinant artifact without requiring a provider connection. Required future metadata are qubit-to-spin-orbital ordering, particle-number and spin recovery, shot count, readout-mitigation policy, circuit depth, and raw-sample hash.

The proposed RA-BSQD interface should keep sampling, recovery, subspace construction, and diagonalization as separate modules. That allows a classical sample source or ML proposal to be tested now, while preserving a clean boundary for a future circuit source. Provider calls, emulator/HQC calls, and physical QPU calls remain zero.
