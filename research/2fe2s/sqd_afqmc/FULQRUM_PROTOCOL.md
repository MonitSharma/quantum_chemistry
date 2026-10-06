# Fulqrum Q1 protocol: frozen 2Fe–2S selected spaces

## Scope

Q1 validates Fulqrum as a classical projected-Hamiltonian/eigensolver component on the already frozen CAS(30e,20o) RHF-basis selected spaces. It does not use QPU services, sampling, VQE, AFQMC, Phase-B amplitudes, or a full-CAS wavefunction. The benchmark never regenerates the Hamiltonian or the historical K=1000 state.

## Frozen inputs

- Hamiltonian: `results/fe2s2_classical/fe2s2_40q_rhf_basis.npz`; SHA256 `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`.
- Historical K=1000 determinant core: `results/dynamical_sci/k1000_v1/input/core_manifest.json`; set hash `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`; ordered hash `194eee3e31c832c95c843eb963142a756f2252e414cce597877c48cf02d7272c`.
- Starting vector: committed `core_coefficients.npy`, used verbatim and normalized only after its loader confirms unit norm. Its file digest differs from the historical manifest digest; the adjacent recovery manifest documents the recovered vector. This provenance caveat is retained in every validation record.
- Larger spaces: nested prefixes of `results/dynamical_sci/k1000_stage2b/cache/arm_a_top_L.json`, the deterministic residual-plus-two-hop Arm A list. The first 1,000 determinants remain the frozen historical core. No full-CAS amplitudes influence additions.

The active particle sector is 15 alpha + 15 beta electrons in 20 spatial orbitals (40 spin orbitals).

## Fulqrum mapping and ordering

Repository determinant integer bit 0 is spatial orbital 0. The bridge serializes each spin occupation most-significant orbital first, beta half followed by alpha half, with 40 characters total. The conversion and inverse conversion enforce the 15/15 sector and round-trip all frozen core determinants.

Fulqrum's full-string `Subspace` constructor sorts input strings. Therefore input-list position cannot be assumed to be matrix index. All parity checks and initial/eigenvector arrays map Fulqrum indices through `SubspaceHamiltonian.get_n_th_bitstring`. Coefficients are mapped back to the repository determinant order before overlap calculations. This index reconciliation is essential and is covered by the parity gate.

## Numerical method

For every K, both Fulqrum and the trusted repository sparse-connected solver use the exact same determinant support and the same NPZ-derived integrals. The repository path is `build_sparse_hamiltonian` + `solve_sparse_ground_state`; Fulqrum uses its matrix-free `SubspaceHamiltonian` / SciPy eigensolver interface. The initial vector contains the frozen K=1000 coefficients on the core and zero on additions.

Gates:

- Matrix-element examples cover diagonal, alpha/beta singles, same-spin and opposite-spin doubles, and disconnected pairs; require maximum absolute difference below (10^{-10}) Ha.
- K=1000 and each larger point require energy difference at most (10^{-9}) Ha and independently measured residual norms at most (2	imes10^{-8}) Ha. Report wavefunction overlap after explicit order mapping.
- Scaling is sequential and stops at the first failed point. The 2k/5k/10k spaces are nested and are never selected using a full-CAS answer.

## Runtime protocol

The server topology is inspected before binding. For single-node measurements use only that NUMA node's physical cores; for two-node measurements bind the union of physical cores and memory to exactly those nodes. Set Block2/Fulqrum OpenMP threads to the requested count and keep MKL, OpenBLAS, and NumExpr at one thread each. Preserve exact affinity, NUMA, thread count, software versions, and command lines in JSON.

Long runs use a checked PID, `nohup`, log, and per-K atomic JSON checkpoints. Resume only when the frozen determinant hash matches. Do not run AFQMC, hardware, emulators, or production calculations as part of Q1.

## Reproduction

From the repository root, use its existing `.venv`:

```bash
.venv/bin/python scripts/fulqrum_q1/run_benchmark.py --phase validate --root . --out results/fulqrum_q1_2fe2s
.venv/bin/python scripts/fulqrum_q1/run_benchmark.py --phase scale --root . --out results/fulqrum_q1_2fe2s --sizes 2000 5000 10000
```

Use the saved `run_validation.sh` and `run_scaling.sh` for the recorded pinned server configuration. Validation must pass before the scaling command is allowed.
