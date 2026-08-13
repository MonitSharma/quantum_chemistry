# BUDGET-SQD SCI QAT Phase B.2 Final Report

Status: `B2_PRODUCTION_SCI_SOLVER_BLOCKED`

Hardware recommendation: `STOP_QAT_BUDGET_SQD_SCI`

This was a local-only, zero-HQC audit. The B1 admission certificate remains
`B1_UNITARILY_EQUIVALENT`; the canonical Tracker FCIDUMP SHA-256 is
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`. The
historical B-R pilot and raw physical artifacts were preserved. The previous
pilot prose inconsistency is documented in
`results/qat_phase_b2_2fe2s/reports/PHASE_BR_PILOT_AUDIT.md`.
The live Tracker snapshot was retrieved at `2026-08-12T18:15:03+08:00` from
source commit `29bf4d07fa3a16c8d280e717780633299da84c27`; its submissions-file
SHA-256 is recorded in `results/qat_phase_b_2fe2s/tracker_snapshot.json`.

## Required answers

1. The evaluated solver was the internal explicit-joint SCI solver in
   `chemistry/budget_sqd/fixed_subspace_solver.py`, with SciPy eigensolvers
   and a matrix-free `Hx` path above 500 determinants.
2. Yes. It accepts arbitrary `(alpha_bits, beta_bits)` joint determinants;
   no Cartesian product is used in the B2 primary path.
3. The Slater–Condon kernel was checked against PySCF, matrix-free `Hx` had
   maximum error `0.0` on the validation instance, and nested variational
   monotonicity passed. Relevant tests: 10 passed, 1 integration test
   deselected.
4. The strongest pure-classical B2 run reached `-116.323874149 Eh`,
   `281.551 mHa` above live HCI.
5. 100 mHa error: not achieved.
6. 50 mHa error: not achieved.
7. 10 mHa error: not achieved.
8. 5 mHa error: not achieved.
9. 1 mHa error: not achieved.
10. Live Tracker quantum/hybrid target: HI-VQE `-116.6046821 Eh`.
11. No B2 method crossed HI-VQE or HCI.
12. Exact physical seeds are frozen independently for `H2_v2_25`,
    `H2_v2_50`, and `H2_v3_confirm_01` through `03`; hashes and ordering are
    in `seeds/quantum/quantum_seed_provenance.json`.
13. Matched seed comparisons were run at `r=5` with HF plus exactly five
    explicit joint additions. They are exploratory because the solver gate
    failed.
14. Common checkpoints were 6, 25, 50, 100, and 250 explicit joint
    determinants; no Cartesian expansion was used.
15. The frozen downstream proposal tail was the same ASCI ordering for all
    seed families; candidate counts are recorded in the trajectory CSV.
16. No certified reduction in SCI iterations can be claimed.
17. No certified reduction in determinant count can be claimed.
18. No certified reduction in candidate evaluations can be claimed.
19. No certified wall-time reduction can be claimed.
20. Exploratory trajectories remain far from HCI; no convergence claim is
    promoted.
21. Physical determinant survival is recorded in the rediscovery artifact;
    the earlier `H2_v3_confirm_01` historical discrepancy is `3/4`, not all.
22. Final coefficients are recorded where the determinant entered the K=500
    ASCI space; absent entries are explicit nulls.
23. One recorded physical determinant met the prospective `|c| >= 1e-3`
    diagnostic threshold in the K=500 ASCI reference.
24. Classical rediscovery ranks are recorded per determinant in
    `rediscovery/quantum_determinant_rediscovery.csv`.
25. No unusually early important-determinant discovery claim is made.
26. 100 random matched-cardinality controls were run as seed-level
    diagnostics; they do not rescue the failed production gate.
27. 100 excitation-rank-matched random controls were run with the same
    limitation.
28. Strong classical replacements were included through ASCI, HF-coupling,
    MP2/EN2 proxy, diagonal-connected, and denominator-proxy seed families.
29. The measurement-ranked versus Hamiltonian-ranked physical-support
    diagnostic is in `ablations/quantum_oracle_diagnostic.csv`; it is
    diagnostic only.
30. The B2 evidence cannot distinguish a quantum-support bottleneck from a
    ranking bottleneck because the production solver gate failed first.
31. The earlier fixed-budget `r=5` utility did not translate into a certified
    production SCI result.
32. No consistent quantum-seeded production advantage was established across
    the five jobs.
33. No credible quantum-seeded convergence acceleration is claimed.
34. No credible determinant-discovery advantage candidate is claimed.
35. No result beat the live Tracker quantum entry.
36. Strongest defensible paper claim: historical physical H2 samples can be
    decoded reproducibly and audited as exact joint determinants, while this
    B2 local solver did not reach a regime where downstream seed advantage is
    inferable.
37. Another H2 experiment is not recommended.
38. The package stops this 2Fe–2S SCI hardware line; a future N₂ decision is
    outside this run and requires its own protocol.
39. New hardware jobs submitted: `0`.
40. New HQC spent: `0`.

## Decision and reproducibility

The best B2 energy observed over pure-classical and exploratory seeded spaces
was `-116.332017056 Eh`, `273.408 mHa` above HCI. The required pure-classical
gate was not met—the result remained more than 100 mHa from HCI—so the correct decision is
`B2_PRODUCTION_SCI_SOLVER_BLOCKED`, not a negative quantum-seed result.

Primary artifacts are under
`results/qat_phase_b2_2fe2s/`, including the frozen protocol, solver
validation, five independent physical seed provenance, exact cardinality
manifests, production curves, trajectories, target crossings, rediscovery,
random controls, oracle diagnostic, ten figures, tables, and hard validator.

The environment check passes all 103 pinned requirements. `qiskit==2.5.1`,
`pytest==9.1.1`, and the optional `block2==0.5.3` are installed in
`.venv-qtm`; the bounded block2 smoke artifact was regenerated locally.
`numba` is optional and was left absent because the pinned environment
requires `llvmlite==0.48.0`; the Slater–Condon implementation uses its tested
Python fallback. Dice/SHCI is recorded as unavailable; no required B2 input
file or folder is missing. The full repository suite passes: 58 passed, 19
deselected, and the Guppy/HUGR compile smoke passes.

No provider, emulator, costing, network execution, or hardware submission
was performed. The hard validator passes:
`results/qat_phase_b2_2fe2s/validation/validate_qat_phase_b2.json`.
