# Q2c design note: test AFQMC estimator and guide choices for 2Fe–2S

**Status: proposal only. No Q2c calculation or code change is authorized by this note.** Q2b remains reference-blind; no external reference energy or post-hoc AFQMC bias was used here.

## Decision inherited from Q2b

The fixed Q2b panel used the existing CAS(30e,20o), (15α,15β) Hamiltonian and validated Cholesky vectors, with the existing `reoptimized_topK` trials K=100 and K=1000. Both K groups ran three fresh seeds to τ=20, with dt=0.005, 1,024 global walkers, eight MPI ranks, and 128 walkers/rank. The reference-blind group stationarity gate returned `Q2B_STANDARD_AFQMC_NO_GO`. No common accepted burn-in was found for either group, so no group SE or plateau energy is claimed.

The adaptive helper returned `STOP_NO_GO` for both groups, and the 2048-walker trigger was false. Under that frozen rule, the limited τ=30/τ=40 replacements were not launched. The observed trajectories remained finite and the population-control guard did not fire; the no-go is driven by energy stationarity and its correlated uncertainty, not a detected population collapse. Candidate τ≥10 diagnostics still show substantial block autocorrelation and late-window changes. Because the protocol did not pass, the reference energy remains unavailable to this record and Q2 calibration is not resumed.

The Q2b result is scoped to this conventional ipie ph-AFQMC setup and the two compact multideterminant guides. It does not establish that every AFQMC formulation or trial will fail. It does establish that this setup is not currently qualified as the reproducible downstream evaluator for the proposed hybrid workflow.

## Literature finding that motivates Q2c

A May 2026 arXiv study benchmarks ph-AFQMC for [2Fe–2S], [4Fe–4S], and FeMo using coupled-cluster hierarchies and DMRG multi-Slater trials. It reports that improving a symmetry-broken guide can produce an inverted energy trend, and attributes the effect in part to the measurement trial; it reports improved energies when a mean-field reference is used for measurement while a higher-order coupled-cluster trial guides the walkers. This is directly relevant to the current Fe–S project, but it is a recent preprint and should be treated as a hypothesis-generating result until independently reproduced: [Kjønstad et al., arXiv:2605.03270](https://arxiv.org/abs/2605.03270).

A separate recent Fe–S trial-selection study reports sensitivity of ph-AFQMC to UHF trial choice and highlights overlap decay and importance-sampling quality as distinct concerns: [Kjønstad et al., arXiv:2605.03981](https://arxiv.org/abs/2605.03981). Published transition-metal AFQMC work also uses single- and multi-Slater trials and gives useful protocol context for Fe–S models: [Lee et al., J. Phys. Chem. A 128, 1300 (2024)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10895656/).

These papers separate several mechanisms that Q2b deliberately did not conflate: walker/guide equilibration, force-bias and overlap behavior, phaseless-constraint bias, and the choice of mixed-estimator bra. A lower energy from changing the measurement state would not itself demonstrate that the guide equilibrated or remove phaseless bias.

## ipie 0.7.1 code/API assessment

The installed ipie API exposes the guide trial to the propagator and estimator handler. The guide supplies overlaps, Green's functions, force bias, and the phaseless constraint. Its custom-observable API permits an `EstimatorBase` subclass to be attached through `afqmc.run(additional_estimators=...)`; the estimator can accumulate MPI-summed weighted numerators and denominators at each block. Particle-hole multi-determinant trials are supported through `ParticleHole` classes. See the versioned [ipie 0.7.1 Python API](https://ipie.readthedocs.io/en/0.7.1/python_api.html) and [theory overview](https://ipie.readthedocs.io/en/0.7.1/theory.html).

This suggests a narrow later prototype: keep a single, unchanged guide trial for propagation, and add a second estimator that evaluates the mixed local energy using a separately constructed measurement trial on the *same walker population*. Record the ordinary guide estimator and alternate measurement estimator in the same trajectory, with paired seeds. That isolates the estimator-bra effect without changing the stochastic walker history. The measurement implementation must recompute the required Green's functions and local energy using the measurement trial's overlaps and contractions; it must not alter the trial object used by the propagator or silently replace the phaseless constraint.

Before any production use, a prototype would need deterministic small-system tests for (1) agreement with ipie's ordinary estimator when measurement and guide trials are identical, (2) correct weighted numerator/denominator reduction across MPI ranks, (3) no mutation of guide overlaps/Green's functions that affects the next propagation step, and (4) finite and reproducible paired estimates. A different-bra mixed estimator is not variational in general. The report must call it a distinct estimator and must not describe an energy shift as an improvement in equilibration.

The ipie API documents walker restart files, but a restart does not restore the RNG state, energy shift, or population-control bookkeeping, so a restart is not bitwise identical to uninterrupted propagation. Any later comparison must preserve those semantics and analyze restarted segments with an explicit re-equilibration rule. For Q2b, the τ=30/40 rule instead specified longer replacement trajectories from their initial states, not concatenated segments.

## Recommended Q2c questions and sequence

If Q2c is separately authorized, use the same Hamiltonian, Cholesky vectors, orbital ordering, and frozen Q2a guide files. Do not use the reference to select a trial, measurement state, timestep, or burn-in.

1. **First audit observables already available at low cost.** Recover per-run force-bias-bound counts, overlap diagnostics if supported, hybrid-energy-bound behavior, and walker effective population. Compare them with Q2b energy drift. This helps distinguish a poor importance function from a pure autocorrelation problem.
2. **Paired guide/measurement test.** Run one K=1000 guide with the ordinary estimator and a candidate mean-field measurement bra computed on the same walkers and blocks. Use a short preflight only after validating identical-bra parity. A second guide/trial may be considered only if this experiment shows a clear estimator-bra effect.
3. **Symmetry/trial quality only if needed.** Review available Q2a orbitals and projectors before creating new trials. Consider a spin-symmetry-aware trial or an independently validated DMRG/CC multi-Slater guide only with fixed provenance and a separate resource cap. Do not infer that larger K alone repairs stationarity.
4. **Requalify stationarity before bias.** Any proposed configuration must pass a prospectively written multi-seed stationarity/precision gate before the external reference energy is unsealed. If it fails, stop AFQMC's role as the downstream evaluator for this project rather than escalating population or projection time without bound.

## Alternatives and limits

- A different phaseless constraint or symmetry-preserving guide could change the walker distribution and must be treated as a new method with its own controls; it is not a drop-in fix for Q2b.
- Free-projection AFQMC removes the phaseless constraint but restores the sign/phase problem, whose signal-to-noise typically degrades rapidly with projection time. It is suitable only for a tightly bounded short-time diagnostic from a very good initial state, not a presumed replacement production evaluator. ipie documents this limitation in its [AFQMC theory guide](https://ipie.readthedocs.io/en/0.7.1/theory.html).
- Smaller timestep or more walkers can address timestep/population bias but do not directly repair a failed stationarity gate. Q2b did not identify population collapse and did not run 2048 walkers.
- If an independently designed Q2c test cannot establish a stable evaluator within a fixed budget, remove conventional ph-AFQMC from the hybrid evaluation path and retain it only as a documented exploratory method.

## Scope boundary

This note is a literature/API/code-path assessment only. It implements no guide/measurement decoupling, starts no new AFQMC job, reads no reference energy, and contacts no quantum provider. A Q2c implementation or run requires a separate explicit decision after review of this proposal.
