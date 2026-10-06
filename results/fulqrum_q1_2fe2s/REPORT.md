# Fulqrum Q1 report: 2Fe–2S frozen selected spaces

**Decision: FULQRUM_STRONG_GO.** Fulqrum reproduces every tested projected matrix element and all four selected-space ground states. The K=5000 CSR and fast-CSR routes reduce eigensolve time from about 19.9 s matrix-free to about 0.18 s, with modest measured memory use. This is a strong case for Fulqrum as the classical projected eigensolver in the proposed SQD → compact trial → ph-AFQMC pipeline.

## Scope and provenance

This is an entirely classical benchmark on the frozen CAS(30e,20o) / (15α,15β) RHF-basis problem. No QPU, cloud provider, emulator, VQE, Phase-B/full-CAS amplitude, AFQMC, or quantum sampling was used. The active Hamiltonian is the SHA-verified `results/fe2s2_classical/fe2s2_40q_rhf_basis.npz` (`60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`). The historical K=1000 core and its order hashes are frozen and checked by the loader. K=2000/5000/10000 are nested prefixes from the deterministic Stage 2b Arm A residual-plus-two-hop candidate ranking; the K=1000 core was not regenerated.

The historical coefficient-file digest differs from the digest in its old manifest. The committed vector was used verbatim, and the recovery manifest documents its provenance. This caveat is preserved in `validation.json`.

## Correctness

The mandatory deterministic matrix-element parity gate checked diagonal, alpha/beta singles, same-spin doubles, opposite-spin doubles, and disconnected pairs.

- Gate: **PASS**
- Maximum absolute matrix-element difference: **1.421e-13 Ha** (gate (10^{-10}) Ha)
- K=1000 Fulqrum energy: **-116.32894235281768 Eh**
- K=1000 trusted energy: **-116.32894235281776 Eh**
- K=1000 absolute difference: **8.527e-14 Ha**
- K=1000 wavefunction overlap: **1.000000000000**
- Maximum residual across tested sizes: **2.342e-13 Ha**

The bridge uses the repository’s bit-0-is-orbital-0 determinant integers, encodes each spin half most-significant-orbital first, and supplies beta followed by alpha. A crucial implementation detail discovered during validation is that Fulqrum sorts full strings on subspace construction. We now map every vector index via `get_n_th_bitstring`; the same explicit mapping is applied to the initial and eigenvectors. An initial apparent parity failure came from comparing vectors in different determinant orders, not from an integral or fermionic-sign mismatch. The final matrix-element and eigenvector parity checks use the mapped order.

## Nested-space scaling

Both solvers used the same determinant support at each K. The trusted path uses `build_sparse_hamiltonian` and `solve_sparse_ground_state`. Fulqrum uses its matrix-free projected operator in this scaling table. Fulqrum operator construction (0.676 s) is shared across the nested points; it is included once in the conservative Fulqrum total below. The existing solver total includes its Hamiltonian build and eigensolve.

| K | E existing (Eh) | E Fulqrum (Eh) | ΔE (µEh) | residual existing | residual Fulqrum | overlap | reference total (s) | Fulqrum matrix-free total* (s) | peak RSS (MiB) | matrix nnz |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | -116.328942352818 | -116.328942352818 | 0.000000 | 1.55e-13 | 3.49e-14 | 1.000000000000 | 45.511 | 76.912 | 543.1 | 95,916 |
| 2000 | -116.388185346332 | -116.388185346332 | 0.000000 | 1.48e-13 | 1.27e-13 | 1.000000000000 | 108.312 | 73.394 | 390.4 | 227,274 |
| 5000 | -116.400104888487 | -116.400104888487 | -0.000000 | 2.01e-13 | 2.34e-13 | 1.000000000000 | 168.934 | 20.816 | 394.4 | 670,656 |
| 10000 | -116.406469020037 | -116.406469020037 | 0.000000 | 2.13e-13 | 2.08e-13 | 1.000000000000 | 418.311 | 33.890 | 399.0 | 1,658,184 |

*Fulqrum total = shared operator build + subspace construction + matrix-free eigensolve. RSS is each solve process high-water RSS; it is not a per-allocation or system-wide memory measurement. Machine-readable full records are in `scaling/*.json`, `scaling.csv`, and `summary.json`.

The K=10000 trusted sparse build/solve completed in 418.3 s; Fulqrum matrix-free completed in 32.9 s after 0.28 s subspace setup. The measured process peak stayed below 1 GiB. On this evidence, 36 GiB is ample for the tested K≤10000 spaces. Larger K memory is not certified by linear extrapolation.

## Fulqrum representation comparison at K=5000

All three backends pass the energy and residual gates and produce the same eigenvalue. `fast_csr` is marginally fastest including its conversion; `csr` uses less peak RSS. Both are clearly preferable to matrix-free eigensolve time for this K.

| Backend | Eigensolve (s) | Conversion (s) | Eig + conversion (s) | Peak RSS (MiB) | nnz | matrix data (MiB) | Energy (Eh) |
|---|---:|---:|---:|---:|---:|---:|---:|
| matrix_free | 19.868 | 0.000 | 19.868 | 383.3 | 0 | 0.0 | -116.400104888487 |
| csr | 0.181 | 0.201 | 0.383 | 486.1 | 670,656 | 7.7 | -116.400104888487 |
| fast_csr | 0.182 | 0.105 | 0.287 | 595.9 | 670,656 | 7.7 | -116.400104888487 |

For production-sized repeated eigensolves, use CSR when a materialized sparse representation fits; prefer fast-CSR only when the small additional time benefit is worth its higher observed process RSS. Matrix-free remains useful when matrix storage becomes limiting.

## Thread and NUMA comparison

The server is a four-socket Intel Xeon Gold 6154 system with 18 physical cores per socket and SMT2 (144 logical CPUs total), exposed as NUMA nodes 0–3. The thread ladder uses K=5000 matrix-free and physical CPUs only: 1/9/18 cores on NUMA node 0; 36 cores across exactly nodes 0 and 1. All runs used `OMP_PROC_BIND=close`, `OMP_PLACES=cores`, `OMP_DYNAMIC=FALSE`, and one thread for MKL/OpenBLAS/NumExpr.

| Configured physical cores | Fulqrum eigensolve (s) | Peak RSS (MiB) | Energy (Eh) | physical CPU IDs | memory NUMA nodes |
|---:|---:|---:|---:|---|---|
| 1 | 195.825 | 362.0 | -116.400104888487 | 0-0 | 0 |
| 9 | 29.412 | 384.6 | -116.400104888487 | 0-8 | 0 |
| 18 | 19.814 | 384.1 | -116.400104888487 | 0-17 | 0 |
| 36 | 15.447 | 385.8 | -116.400104888487 | 0-35 | 0,1 |

Going from 18 to 36 cores gives a **1.28× speedup** and reduces wall time by **22.0%** for twice the cores. That is a real but moderate gain. The saved `numactl` launch commands constrain process CPU allocation to those listed physical IDs and memory to the listed NUMA nodes; a separate direct check confirmed those effective sets. OpenMP’s `close` binding pins its calling thread to an individual CPU, so the JSON distinguishes that thread affinity from the full process allocation. The binds exclude SMT siblings; no logical-thread oversubscription was found. For this workload, matrix-free has diminishing returns above 18 cores. CSR is so much faster that the 36-core matrix-free result is not a reason to reserve two sockets for the usual K≤5000 projected solve. On this server, use **18 physical cores on one NUMA node** as the default; use 36 only for a time-critical matrix-free run after confirming that the CSR route is memory-infeasible at the target K.

The exact commands, environment variables, affinity and software versions are recorded in each JSON and the executable scripts under `results/fulqrum_q1_2fe2s/`. The 36-core CPU set is 0–35, bound to NUMA memory nodes 0,1. The benchmark ran with Fulqrum 0.4.5, source SHA `3a7bfa0be2f3a8d25c569354ef5333e3e24c8d1d`, qiskit-addon-sqd-hpc SHA `8ede7ac5857166597da01f700c21dbe502509f61`; compiler/runtime provenance is included below.

## Memory and architecture

- Largest measured K: **10000**, peak process RSS **543.1 MiB**.
- A 36 GiB workstation has substantial headroom for K=10000 based on this Linux measurement.
- This does **not** prove a particular Apple Silicon build works. The tested compiled extensions are Linux x86_64, GCC 13.3, GNU `libgomp`; macOS arm64 and its OpenMP installation were not tested.
- The K=5000 materialized CSR matrix contained 670,656 entries (7.7 MiB for CSR arrays).

## Software and hardware record

- Fulqrum 0.4.5; upstream source checkout `3a7bfa0be2f3a8d25c569354ef5333e3e24c8d1d`.
- qiskit-addon-sqd-hpc submodule `8ede7ac5857166597da01f700c21dbe502509f61`.
- Python: `3.11.16 (main, Aug 14 2026, 15:35:36) [Clang 22.1.3 ]`; NumPy 2.4.6; SciPy 1.17.1.
- Compiler: GCC 13.3.0; compiled extensions link GNU `libgomp.so.1`.
- CPU: Intel Xeon Gold 6154, 4 × 18 physical cores, SMT2; NUMA nodes 0–3, each a physical socket.
- Build used the existing repository `.venv`; no environment recreation or unrelated dependency upgrade was performed.

## Q2 recommendation

**Proceed to Q2 design and trial-quality calibration.** Q1 establishes that Fulqrum is a trustworthy, independently residual-checked projected eigensolver on the frozen spaces through K=10000, with exact agreement to the existing solver and a substantial sparse-backend runtime advantage. The next milestone can test the specific scientific question—compact classical trial quality versus ph-AFQMC bias—using frozen, independently chosen trials (for example 1, 10, 50, 100, 250, 500, and 1000 determinants) and the trusted 2Fe–2S energy reference.

This Q1 result does not itself establish AFQMC trial quality or justify a QPU workflow. Q2 should first select/validate an AFQMC implementation and establish trial/reference data requirements; no AFQMC package was installed or run here.
