# Weekend Budget-SQD discovery report (final decision)

The approved bounded pilots are complete. Frozen B7/B8/B9 history is unchanged; all new numerical pilots use current-QAT FCIDUMP hashes recorded in `HAMILTONIAN_MANIFEST.json`.

## Current evidence

| system | method | reported energy (Eh) | determinants | wall time | status |
|---|---|---:|---:|---:|---|
| 4Fe4S | TrimCI K10k | −325.859310 | 10,512 | 41.2 s | rejected for promotion |
| 4Fe4S | TrimCI K50k | −326.375488 | 53,158 | 307.0 s | rejected for promotion |
| 4Fe4S | COO K10k | −326.703908 | 10,512 | 225.0 s | HOLD |
| 4Fe4S | COO K50k | −326.786024 | 53,158 | 904.9 s | HOLD; best current 4Fe4S pilot |
| 2Fe2S | TrimCI K10k | −116.352550 | 10,512 | 37.0 s | HOLD |
| 2Fe2S | COO K10k | −116.511617 | 10,512 | 92.3 s | HOLD |
| 2Fe2S | COO K50k | −116.527668 | 53,158 | 1,338.5 s | HOLD; best current 2Fe2S pilot |
| N2 1.10 Å | TrimCI K10k | −108.534957 | 10,512 | 474.3 s | HOLD |
| N2 1.50 Å | TrimCI K10k | −108.856480 | 10,512 | 81.2 s | HOLD |
| N2 3.00 Å | TrimCI K10k | −108.918727 | 10,512 | 20.6 s | HOLD; K50k failed closed |

The energies above are reported by the upstream TrimCI result object and are not silently relabelled as QAT results; each result carries the exact live-QAT hash. The N2 K50k attempt was stopped after intermediate energies became less negative than the completed K10k result, violating the expected nested-space monotonicity check.

## Decisions so far

- TrimCI without orbital optimization: **REJECT** for the current 4Fe4S promotion path after the K10k/K50k ladder.
- COO: **HOLD**. It materially improves compactness/energy over the same-budget TrimCI controls, but does not reach the live HCI baseline in the tested budgets.
- AFQMC-SQD: **HOLD / diagnostic only**, not run and never a final variational result.
- ML/generative proposals: **HOLD**, no reproducible checkpoint or deterministic pilot yet.
- RA-BSQD and all quantum circuits: **design only**; QPU, emulator, provider, and HQC usage remain zero.

## Final recommendation

Use COO as the best classical representation candidate, but freeze it as **HOLD**, not as a QAT-winning result. The first future hardware demonstration should target N2 at 3.00 Å because it has the smallest observed campaign gap and a 56-qubit direct mapping. Before any hardware preparation, run a matched fixed-budget classical residual control and diagnose the N2 K50 monotonicity failure. Keep Helios preparation, emulator use, and physical QPU execution on HOLD.

The machine-readable decision matrix is `results/weekend_budget_sqd/WEEKEND_FINAL_DECISION.json`; the archive hash is recorded in `HPC_ARCHIVE_MANIFEST.json`.

The current HPC archive is `/home/hclau/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz`, SHA-256 `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`, recorded in `HPC_ARCHIVE_MANIFEST.json`.

## Direct closeout answers

1. Strongest architecture: classical COO core plus symmetry-recovered residual SQD, with quantum sampling strictly downstream of a fixed classical budget.
2. Best 2Fe2S compact pilot: COO K50k, −116.527668 Eh, 53,158 determinants.
3. Best representative N2 pilot: TrimCI K10k at 3.00 Å, −108.918727 Eh, 10,512 determinants.
4. Best 4Fe4S compact pilot: COO K50k, −326.786024 Eh, 53,158 determinants.
5. COO materially changed compactness: yes; at 4Fe4S K10k it improved by 844.6 mHa over non-COO TrimCI, and at 2Fe2S K10k by 159.1 mHa.
6. TrimCI reproduction: the bounded supplied Fe4S4 K20 test missed by 404.6 mHa; no reproduction claim.
7. AFQMC-SQD: literature supports diagnostic use, but no campaign execution or final variational claim.
8. Learned/generative proposals: no reproducible checkpoint was available; measurable value not established.
9. Failed methods/gates: non-COO TrimCI promotion, supplied bounded TrimCI reproduction, N2 K50 monotonicity, and converged DMRG smoke.
10. Fundamental versus implementation limits: TrimCI/COO gaps are empirical method/representation limits at tested budgets; DMRG and N2 K50 failures are implementation/integration gates; ML/AFQMC are evidence gaps.
11. First hardware candidate: N2 at 3.00 Å, because it had the smallest observed gap and a 56-qubit direct mapping.
12. Classical core to freeze: exact live-QAT FCIDUMP plus the best fixed COO/TrimCI determinant set, with hash and determinant budget frozen.
13. Quantum residual: symmetry-valid determinants absent from that core, not a replacement ground-state solver.
14. Circuit family: number-conserving residual sampler feeding computational-basis SQD.
15. Gate/depth estimate: N2 design range 300–600 two-qubit gates and depth 75–200; see the resource JSON for all systems.
16. HQC cost: unpriced design estimate only; no cost submission or provider call authorized.
17. Shot ladder: 100, 250, 500, 1000.
18. Matched classical residual control: same determinant budget, symmetry sector, duplicate policy, and projected diagonalization tolerance.
19. Quantum incremental utility: lower exact projected variational energy or equal energy at materially smaller classical determinant cost.
20. Success/failure: success requires improvement over the matched classical residual; otherwise reject quantum utility.
21. Helios-1E preparation: HOLD.
22. Physical QPU: HOLD.
23. Do not pursue: blind TrimCI determinant scaling, unbounded optimizer tuning, N2 K50 retry before semantic diagnosis, and AFQMC as a primary variational method.
24. Systems ranked: N2 3.00 Å, 2Fe2S, 4Fe4S.
25. Method families ranked: COO, TrimCI, DMRG control, QSCI/AFQMC diagnostic, ML/generative proposal.
26. Branch: `research/weekend-budget-sqd-discovery`.
27. Final HEAD: `28eb41791def28358cd86962978852a7dd58ff43`.
28. Execution SHA: upstream TrimCI `438dafd51c1680a67cdcf85f2dd96497e004540a`; campaign `28eb417`.
29. HPC archive SHA: `8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222`.
30. QAT snapshot: commit `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`; exact hashes are in the Hamiltonian manifest.
31. Methods tested: TrimCI, COO, DMRG smoke control, QAT audit, architecture/resource design; AFQMC and ML were literature/audit lanes only.
32. Methods promoted: none; COO is the leading HOLD candidate.
33. Tests: 6 focused weekend tests passed; missing optional dependency failures are recorded separately from scientific failures.
34. Dependency caveats: HPC required isolated `block2`, NumPy, PySCF, and TrimCI installation; the initial system Python lacked NumPy.
35. Remaining risks: upstream TrimCI energy-field semantics, N2 K50 nested-space failure, live-QAT versus historical hash differences, and unpriced future quantum costs.
36. Next step: diagnose the N2 semantic failure and build a matched classical residual benchmark before any hardware preparation.
