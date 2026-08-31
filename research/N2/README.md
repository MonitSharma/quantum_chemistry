# N₂ — representation, convergence, and a bounded quantum role

## Research question

The N₂ benchmark is the project’s cleanest representation stress test: 14 electrons in 28 orbitals (`14e/28o`) in cc-pVDZ, especially at the stretched geometry `R = 3.00 Å`. The goal is not to force the entire problem onto quantum hardware. It is to identify whether a small, difficult correlated sector can be learned or sampled quantum-mechanically and then used to improve a full-space HPC calculation.

The target reference at 3.00 Å is the QAT HCI value `-108.9614962 Eh`; the strict campaign target is `-108.9614972 Eh`. These are comparison gates, not proof that any lower number is converged.

## Provenance and baseline

The campaign audited two FCIDUMP files: historical SHA `5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb` and weekend SHA `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e`. Their bytes differ, but parsed metadata and integrals were identical; the audit classified them `PROVEN_EQUIVALENT`.

The earlier QAT-basis `M=1000` diagnostic reached `-108.96126865463671 Eh`, with discarded weight `3.9520540158e-6`, peak RSS about `27.85 GB`, and wall time about `1672 s`. It was partial and not converged. The QAT repository contributes the frozen nine-geometry Hamiltonians and the 3.00 Å HCI submission; it does not contain our DMRG result or certify our convergence.

## Method progression

1. **Correct-input DMRG controls.** Independent c1/d2h parser paths gave identical Hamiltonian tensors and identical expectation energy on one retained MPS. Their independent finite-`M` energies differed only as optimization spread.
2. **Ordering tournament.** GAOPT/B0, integral Fiedler, covariance Fiedler, covariance two-opt, and a direct proxy graph were compared at `M=500`. GAOPT/B0 was the clear winner.
3. **Scaling test.** B0 remained best at `M=1000`; natural-orbital transforms were validated algebraically but withheld from production because a transformed-FCIDUMP replay was not yet implemented.
4. **Retained-MPS diagnostics.** The explicit 2-PDM covariance fallback completed. It produced a correlation proxy, not true mutual information: the block2 orbital-interaction helper failed with a known pybind cast issue. The CSF distribution had mass `0.9957358`, IPR `16.24`, entropy `3.332`, and top-10 mass `0.7229`.
5. **M=1500 bounded pilot.** A detached, NUMA-bound run completed through `M=1500` with latest energy `-108.96140653021007 Eh`, discarded weight about `1.48e-6`, wall time `5087.7 s`, CPU time `83987.4 s`, and peak RSS about `50.4 GiB`. It was explicitly `partial` and `converged: false`.

## Key N₂ energies

| Calculation | Energy (Eh) | Status / meaning |
|---|---:|---|
| QAT HCI reference | `-108.9614962` | Public benchmark comparison |
| QAT HI-VQE reference | `-108.9612287` | Public hybrid comparison |
| Earlier diagnostic DMRG, `M=1000` | `-108.9612686546` | Partial, not converged |
| Best B0 tournament, `M=500` | `-108.9602687042` | Matched representation diagnostic |
| Best B0 tournament, `M=1000` | `-108.9612668851` | Diagnostic, not converged |
| B0 `M=1500` bounded pilot | `-108.9614065302` | Partial, not converged |
| Historical classical-record `M=2000` comparator | `-108.9614568676` | Finite-`M` comparator, not a new run |

The `M=1500` pilot is approximately `50.34 µEh` above the historical `M=2000` comparator and `89.67 µEh` above the QAT HCI reference. It is evidence of systematic improvement, not a converged result.

## Current interpretation

The difficult component is the stretched-bond correlated valence sector, while the full `14e/28o` Hamiltonian remains too large and expensive to place wholesale on hardware. The appropriate hybrid architecture is therefore:

`small correlated sector → bounded quantum experiment → determinant/orbital/initial-MPS guidance → full-space HPC DMRG → independent replay`

Any quantum pilot must be matched against a classical control, preserve shot/seed/subspace provenance, and demonstrate improvement in a predeclared metric. No physical quantum-hardware pilot, distributed run, or `M≥1500` production escalation is authorized merely by this README.

Detailed campaign context is in [N2_quantum_approach.md](../../N2_quantum_approach.md), with machine-readable evidence in the `results/` N₂ campaign directories.

## Next gate

Complete and archive the representation diagnostic, then report the evidence before requesting a bounded low-`M` continuation. A high-memory production run or hardware experiment requires an explicit go-ahead after that report.

