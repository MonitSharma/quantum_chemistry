# 2Fe–2S Davidson Phase B closeout

Phase B continued from the frozen Phase-A explicit CI state using the identical canonical FCIDUMP (CAS(30e,20o), 15α/15β, M_s=0). The run stopped safely after PySCF could not form an independent Davidson trial direction; it did not reach the requested residual target. No DMRG, quantum hardware, Hamiltonian modification, or Phase-A rerun occurred.

Hamiltonian SHA-256: `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`
Phase-A vector SHA-256 (unchanged): `45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945`
Environment: pinned `.venv-2fe2s-davidson-repro`; 64 threads; CPU affinity `0-15,18-33,36-51,54-69`; NUMA memory interleaved across verified nodes 0–3. `OMP_NUM_THREADS=64`, `MKL_NUM_THREADS=64`, `OPENBLAS_NUM_THREADS=64`, `NUMEXPR_NUM_THREADS=64`, `PYSCF_MAX_MEMORY=450000`.

| State | max_space | requested / completed updates | Input E (Eh) | Output E (Eh) | ΔE lower (Eh) | Input residual (Eh) | Output residual (Eh) | r_out/r_in | Peak RSS (GiB) | Wall (s) | Solver converged | Vector SHA-256 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Phase A | 64 | — | — | -116.60560912042631 | — | — | 6.901558e-07 | — | — | — | certified starting state | `45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945` |
| B64 block 001 | 64 | 32 / 32 | -116.60560912042631 | -116.60560912042840 | 2.089e-12 | 6.901558e-07 | 1.726499e-07 | 0.250161 | 128.7 | 3344.58 | False | `719059bd9c1ef942877259fae3d2c6a954d7d9cbb23e2d45e1fc47ebb16c781c` |
| B64 block 002 | 64 | 32 / 32 | -116.60560912042840 | -116.60560912042868 | 2.842e-13 | 1.726499e-07 | 1.684543e-07 | 0.975699 | 128.7 | 3341.87 | False | `7861eacc7ff7a92a44974ce668d7f35e7376e259575b6276ae804a470d13c132` |
| B64 block 003 (partial; safe stop) | 64 | 32 / 8 | -116.60560912042868 | -116.60560912042881 | 1.279e-13 | 1.684543e-07 | 9.864909e-08 | 0.585613 | 46.1 | 587.57 | False | `1afb972c2f3b8e255e9f55b8a9d095b30705511b1497741e9117817b39e2f347` |

## Verification and outcome

Best independently verified vector: `/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/maxspace64/block_003/attempt_001/fci_ritz_vector.npy`
Vector SHA-256: `1afb972c2f3b8e255e9f55b8a9d095b30705511b1497741e9117817b39e2f347`
Rayleigh energy: **-116.60560912042881 Eh**; change from Phase A -2.501e-12 Eh (-2.501e-6 μEh; -0.002501 nEh). This is a very small lowering and should be treated cautiously.
Residual: 9.864909e-08 Eh; 6.996× lower than Phase A (85.71% reduction). Variance: 9.731643e-15 Eh².
Norm²: 0.999999999999999; RDM energy: -116.60560912042841 Eh; |RDM − direct|: 3.979e-13 Eh; ⟨S²⟩: 5.964e-11.
Fresh verification JSON: `/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/verification/best_state/publication_state_verification.json`. All required hash, norm, and RDM/direct gates passed.

## Safe stop and B96 decision

B64 block 003 produced eight Davidson trajectory updates (residual 1.684543e-7 → 9.864909e-8 Eh), then reported “Linear dependency in trial subspace.” A fresh continuation from that explicit endpoint returned with zero new Davidson updates. The endpoint was preserved and independently verified. This is not two consecutive completed stall-candidate blocks and the four-block hard cap was not reached; therefore the conditional B96 gate was not met and max_space=96 was not launched.

Conclusion: Phase B produced a materially smaller residual and an independently verified, marginally lower Rayleigh upper bound, but stopped before the 1e-8 Eh residual target because the Davidson iteration could not produce a new independent direction. Do not describe the energy delta as a substantial new record. The Rayleigh value remains a variational upper bound; residual alone is not an error bar.

References: Block2 M=4000 −116.60560651330825 Eh; prior direct full-CAS −116.60560899122787 Eh; Phase A/QAT issue #239 −116.60560912042631 Eh.
