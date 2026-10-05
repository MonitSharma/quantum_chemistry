# Product-space SCI and N₂ symmetry/NO DMRG (5 October 2026)

Exploratory tools behind [`docs/STRATEGY_REVIEW_20261005.md`](../../docs/STRATEGY_REVIEW_20261005.md).
No provider calls.

| File | Purpose |
|---|---|
| `psci.py` | Exact Hamiltonian on a product space `S_α × S_β` of half-strings (the SQD/Fulqrum subspace form). Numba cross-spin kernel, Davidson with thick restart and optional S² penalty, ⟨S²⟩ and 1-RDM. Builds the same-spin block densely over all strings, so it is for small orbital counts (2Fe–2S: 15,504 strings). |
| `er_localize.py` | Edmiston–Ruedenberg localization using only active-space ERIs. |
| `run_2fe2s_product_space.py` | Ligand-hole, natural-orbital and canonical string-ranking runs on the tracker 2Fe–2S FCIDUMP. |
| `n2_symmetry_orbital_comparison.py` | Same-schedule N₂ DMRG comparison: C1 canonical vs D2h canonical vs D2h natural orbitals. |
| `n2_d2h_natural_orbital_dmrg.py` | D2h, SU(2) DMRG in irrep-blocked natural orbitals with a warm bond-dimension ladder. |

Tests: `tests/test_product_space_sci.py` checks against PySCF FCI and `selected_ci`.
Dependencies: `pyscf`, `numba`, `block2` (N₂ scripts only).

The N₂ scripts rebuild the full-basis cc-pVDZ Hamiltonian with PySCF in D2h. That is legitimate
only because the N₂ "CAS(14e,28o)" is the whole cc-pVDZ basis: `ECORE` equals the nuclear
repulsion, 8.64322777836 Eh at 3.00 Å, reproduced here. Before any promotion, prove equivalence
with the live FCIDUMP via orbital-rotation invariants: eigenvalues of `h1` and of the
`(pq|rs)` supermatrix, plus `ECORE`.
