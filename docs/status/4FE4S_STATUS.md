# 4Fe–4S Status

**Benchmark:** [QAT issue 58](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/58) — 4Fe–4S (54e, 36o) TrimCI
**Status:** `HOLD`
**Last updated:** 2026-08-29

---

## Target

| Item | Value |
|---|---|
| QAT classical reference | −327.175 Eh (TrimCI) |
| Record threshold | < −327.175001 Eh |
| QAT quantum best | −326.913 Eh (SQD with circuit and orbital optimization) |
| Live FCIDUMP SHA-256 | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |
| Historical frozen SHA-256 | `4ef1d5750ddd…` (`matches_historical_frozen_hash: false`) |
| Active space | 54 electrons, 36 orbitals |

---

## Results

| Method | Basis | Energy (Eh) | vs QAT ref | Wall | Notes |
|---|---:|---:|---:|---:|---|
| Full-COO selected CI K=10,000 | 10,000 | −327.04270232116 | **+132.30 mHa** | 3,716 s | variational |
| EN-PT2 diagnostic | 10,000 | −327.07248498892 | +102.52 mHa | — | **non-variational** |

The EN-PT2 value is lower but **cannot be submitted as a record energy** — it is a
perturbative diagnostic, not a variational bound.

---

## Why it is on hold

A full-COO K=10,000 selected-CI pilot is not a credible path to a 54-electron / 36-orbital
benchmark:

| Issue | Detail |
|---|---|
| Representation too memory-heavy | full-COO stores the dense projected Hamiltonian |
| Basis far too small | 10,000 determinants against a ~1e17 space |
| Gap far too large | 132.3 mHa variational, 102.5 mHa even with non-variational PT2 |

Compare with 2Fe–2S, where Dice reached 1,573,366 determinants and was still 77.7 mHa above
its reference. 4Fe–4S is a substantially harder problem attacked with a substantially smaller
basis.

**Policy:** no new 4Fe work is authorized under the active 2Fe record campaign.

---

## What a credible attack would require

Before another large single-node run:

1. Replace full-COO with a **distributed streaming selected-CI / SHCI / DMRG** design.
2. Generate and reduce the external connected space in a distributed streaming pass, retaining
   only the selected nested Hamiltonian for diagonalization.
3. Reuse the memory-efficient streaming residual engine already proven on 2Fe–2S
   (6,917,503 candidates from 30,192,750 raw excitations at 2.2 GiB peak RSS).
4. Reuse the matrix-free Lanczos path in
   [`fixed_subspace_solver.py:196`](../../chemistry/budget_sqd/fixed_subspace_solver.py) —
   **not** `build_hamiltonian_matrix`, which allocates a dense K×K array.
5. Decide selection criterion and perturbative correction appropriate for strongly correlated
   iron–sulfur Hamiltonians (SHCI/Dice vs ASCI vs HCI vs CIPSI).
6. Consider reoptimizing orbitals between expansions, and generating natural orbitals from a
   larger approximate state first.

---

## Next steps

None scheduled. Resume only after 2Fe–2S is certified and a distributed selected-space design
exists on paper with a memory model.
