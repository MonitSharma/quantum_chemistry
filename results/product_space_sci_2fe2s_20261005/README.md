# 2Fe–2S product-space (SQD-style) feasibility — 5 October 2026

**Classical, exploratory, zero provider calls, no quantum data used.** Purpose: find out what an
SQD/HI-VQE-style subspace needs to contain to get below the Quantum Advantage Tracker HI-VQE
entry (−116.6046821 Eh), and whether a sampler could realistically supply it.

Hamiltonian: canonical tracker FCIDUMP, SHA-256 `bd6ef317…c6c7`, CAS(30e,20o), 15α/15β.
Solver: [`scripts/product_space_sci/psci.py`](../../scripts/product_space_sci/psci.py) builds the exact projected Hamiltonian on a
Cartesian product `S × S` of half-strings, the same subspace form as SQD and Fulqrum. It runs a
Davidson solve with a 0.05 Eh S² penalty. `⟨S²⟩` is evaluated on the physical vector. The solver
matches PySCF FCI and `selected_ci` (see `tests/test_product_space_sci.py`).
All runs rotate orbitals inside the active space. The CAS spectrum is invariant under such
rotations, so each energy is a variational upper bound for the same Hamiltonian.

## Results (4 vCPU container)

| Subspace | Orbitals | Half-strings | Determinants | Energy (Eh) | ⟨S²⟩ | Above Phase B (mEh) | Above HI-VQE (mEh) |
|---|---|---:|---:|---:|---:|---:|---:|
| ≤0 ligand holes | ER-localized | 252 | 63,504 | −116.0525628 | 0.000 | 553.0 | 552.1 |
| ≤1 ligand hole | ER-localized | 2,352 | 5,531,904 | −116.4779330 | 0.120 | 127.7 | 126.7 |
| NO-likelihood top-N | natural orbitals of row 2 | 2,352 | 5,531,904 | −116.5826287 | 0.026 | 23.0 | 22.1 |
| NO-likelihood top-N | same NOs | 3,500 | 12,250,000 | **−116.5951392** | 0.013 | **10.5** | **9.5** |

For comparison, the best repository sampled-subspace energies are −116.4254 (MPS sampling
recovery), −116.4214 (BUDGET-SQD, K=25k) and −116.3743 (Fulqrum product space, 71k). IBM's
published SQD tables reach −116.4537 at 56M determinants. All of these use the canonical RHF basis.
**The same diagonalizer at a fifth of IBM's dimension lands ~140 mEh lower here. The difference
comes from the orbital basis and string ranking.**

## Can a sampler supply the strings?

From the α-marginal of the top-3,500 solution (an optimistic stand-in for perfect sampling of the
exact ground state, two half-strings per shot):

| Shots | Expected distinct half-strings |
|---:|---:|
| 100 | 117 |
| 1,500 | 577 |
| 10,000 | 1,338 |
| 100,000 | 2,555 |

Strings ranked beyond ~1,000 have marginal probability below 5×10⁻⁵ each. Even ideal sampling
inside a Helios-scale budget (≈1,500 shots) supplies only the head of the distribution. The tail
that carries the last ~20 mEh must come from classical ranking or closure. The NO-likelihood
ranking above uses no samples at all.

## Extrapolation (to be measured, not claimed)

An exponential fit through the two NO points (23.0 → 10.5 mEh per +1,148 strings) predicts the
gap falls below the HI-VQE margin (0.927 mEh) near **N ≈ 7,000 half-strings (≈5×10⁷ determinants)**.
That is 45% of the 15,504 half-strings. Re-deriving the NOs from the larger solution should lower
it. This is a two-point estimate with frozen orbitals.

## Reproduce

```
python scripts/product_space_sci/run_2fe2s_product_space.py holes 1 --out OUT
python scripts/product_space_sci/run_2fe2s_product_space.py make-no --from OUT/holes_1 --out OUT
python scripts/product_space_sci/run_2fe2s_product_space.py no 2352 --out OUT
python scripts/product_space_sci/run_2fe2s_product_space.py no 3500 --out OUT --init OUT/no_2352
```

The table rows were produced by the scratch versions of these scripts. Same solver; the runners
were consolidated afterwards. Wall times: 17 min (≤1 hole), 32 min (NO 2,352), 21 min
(NO 3,500, warm start). The same-spin block is built densely over all 15,504 strings
(≈1.9 GB), so the solver is specific to small orbital counts like 2Fe–2S.
`summary.json` holds the numbers, the coverage table and the extrapolation.
