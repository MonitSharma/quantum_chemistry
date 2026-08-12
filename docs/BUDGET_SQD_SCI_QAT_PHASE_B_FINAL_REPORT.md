# BUDGET-SQD-SCI QAT Phase B final report

## Disposition

`QAT_SCI_HAMILTONIAN_MISMATCH`

Phase B stopped at the mandatory exact-Hamiltonian gate. This is a valid
terminal scientific outcome under the protocol. No production SCI energy was
promoted, no Tracker claim was made, and no new HQC was spent.

The existing H2-1 BUDGET-SQD campaign remains frozen at
`R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`. The existing Helios-1 job
was not modified or used.

## Required questions

1. **Are the Hamiltonians exactly equivalent?** No. Headers match, but the
   public Tracker FCIDUMP and the repository canonical FCIDUMP have different
   hashes and numerically different integral arrays. The maximum one-electron
   difference is `1.8322029228190484e-4 Eh`; the maximum restored two-electron
   difference is `4.3212619800489516e-5 Eh`.
2. **Live quantum Tracker target:** HI-VQE, `-116.6046821 Eh`, issue 114.
3. **Live overall Tracker reference:** HCI, `-116.605425 Eh`, issue 187. A
   stronger full-space reference was not independently verified and is not
   promoted.
4. **SCI engine implemented:** None was promoted. The exact-instance blocker
   occurred before SCI implementation could be scientifically interpreted.
5. **SCI validation:** Not applicable; the Phase B solver gate was not opened.
6. **Historical quantum-seed absolute energies:** Not evaluated under Phase B;
   the frozen H2 results are marginal fixed-budget discovery results, not
   absolute QAT-SCI energies.
7. **Matched classical absolute energies:** Not evaluated under Phase B.
8. **Equal determinant count winner:** Not determined.
9. **Equal proposal-budget winner:** Not determined.
10. **First method to reach the QAT quantum target:** None evaluated.
11. **Determinants required:** Not determined.
12. **SCI iterations required:** Not determined.
13. **Candidate evaluations required:** Not determined.
14. **Final versus early convergence:** Not determined.
15. **Quantum-origin determinant survival:** Not evaluated.
16. **Final quantum-origin coefficients:** Not evaluated.
17. **Classical discovery timing:** Not evaluated.
18. **Random-seed unusualness:** Not evaluated.
19. **EN2/HCI/ASCI adversarial result:** Not evaluated.
20. **Was new H2 hardware justified?** No. The exact-Hamiltonian gate failed.
21. **Was a new prospective H2 job run?** No.
22. **New HQCs spent:** `0`.
23. **Prospective absolute energy:** Not applicable.
24. **Prospective result versus QAT quantum target:** Not applicable.
25. **Prospective result versus strongest classical reference:** Not applicable.
26. **Quantum-seeded convergence advantage:** No evidence; not evaluated.
27. **Computational quantum advantage:** Unsupported.
28. **QAT submission:** None can be prepared honestly until the Hamiltonian
   mismatch is resolved and the solver certificate exists.
29. **Strongest defensible paper claim:** The frozen BUDGET-SQD experiment
   demonstrates physical determinant discovery with mixed classical excess;
   Phase B does not establish a QAT-compatible SCI result.
30. **Advance to the 56-qubit N2 phase?** No. That requires a separate goal
   after resolving this exact-instance blocker.

## Audit evidence

- [Live Tracker snapshot](../results/qat_phase_b_2fe2s/tracker_snapshot.json)
- [Tracker baseline report](../results/qat_phase_b_2fe2s/TRACKER_BASELINE_REPORT.md)
- [Hamiltonian equivalence report](../results/qat_phase_b_2fe2s/hamiltonian/HAMILTONIAN_EQUIVALENCE_REPORT.md)
- [Numerical comparison](../results/qat_phase_b_2fe2s/hamiltonian/numerical_comparison.json)
- [Claim audit](../results/qat_phase_b_2fe2s/CLAIM_AUDIT.md)

The Phase B validator is `scripts/validation/validate_qat_phase_b.py`.

## Stop rule

Do not run another H2 job, increase shots, launch Helios, start N2 or 4Fe-4S,
or merge AutoSQD from this phase. Resume only after a fresh, auditable
Hamiltonian source resolves the mismatch.
