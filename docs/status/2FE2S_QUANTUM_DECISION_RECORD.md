# 2Fe–2S quantum decision record

**Decision ID:** `2FE2S_DETERMINANT_PROPOSAL_DYNAMICS_NO_PROMOTION`  
**Recorded:** 2026-09-27  
**Scope:** 2Fe–2S CAS(30e,20o), selected-determinant proposals and the tested static/dynamic quantum-inspired routes.

## Decision

> Static RC-HSQD failed against matched classical controls. Finite-time coherent dynamics showed repeatable differences relative to an incoherent determinant ensemble, but these differences did not translate into superior variational energy versus residual+two-hop SCI selection, nor into complementary fixed-budget hybrid utility. Expanded-candidate Stage 2b confirmed this over 48 matched configurations. Accordingly, determinant-proposal dynamics is not promoted to larger SCI cores or hardware.

This is a **no-promotion decision for the tested determinant-proposal approaches**. It is not a claim that quantum computation in general cannot help with 2Fe–2S or chemistry.

## Evidence chain

| Experiment | What was tested | Result relevant to the decision | Record |
|---|---|---|---|
| Static RC-HSQD v1 | Static residual-feature proposal at $K_C=1000$, against feature-spin-swap and dephased-Givens matched controls; 10 seeds, $B=100,250,500,1000$ | The review’s paired coherent-minus-best-control contrast was negative at every budget: mean $(-3.735,-5.061,-4.969,-5.088)$ mEh, respectively; 0/10 positive seeds at every budget. | [RC-HSQD review and artifact audit](../../research/2fe2s/hybrid/review_2026-09-27/REVIEW_AND_RECOMMENDATION.md); source science report on the reviewed [`2fe2s-quantum` commit](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/results/residual_hsqd/k1000_v1/science/README.md). |
| Stage 2 dynamics panel | Exact/Krylov propagation at frozen $K_C=1000$, initially restricted to core + Arm A top 1,000 | Coherent packets differed from the incoherent ensemble, but the support universe was too restricted to test promotion beyond A’s top 1,000. This motivated the expanded-candidate follow-up. | [Stage 2 panel report](../../results/dynamical_sci/k1000_v1/panel/REPORT.md). |
| Expanded-candidate Stage 2b | Frozen core + Arm A top 10,000; $B=100,250,500,1000$; $t=0.1,0.25,0.5,1.0$; packet sizes 2, 4, 8 | Across 48 matched cells, C beat A in 0, C beat B in 43, C beat phase-scrambled E in 5, and the 50/50 A+C union beat A in 0. | [Stage 2b protocol](../../results/dynamical_sci/k1000_stage2b/PROTOCOL.md), [full report](../../results/dynamical_sci/k1000_stage2b/REPORT.md), [machine-readable summary](../../results/dynamical_sci/k1000_stage2b/summary.json). |

### Static RC-HSQD interpretation

The static result rejects the tested RC-HSQD-v1 proposal/control configuration as a reason to advance this method. It does not erase candidate-specific fixed-budget gains in other historical quantum-sampling campaigns, nor establish a universal failure of sampled selected-CI. The reviewed RC-HSQD contrast is specifically the coherent proposal’s gain relative to the stronger of its paired classical/control alternatives, not a claim about every quantum sampler.

### Stage 2 and Stage 2b interpretation

Stage 2b separated the four times and packet sizes rather than choosing a favorable time after seeing energies. Define gains as $G=E_{core}-E_{augmented}$, so positive contrast means the first-named proposer gives the lower variational energy.

- **Against the strong classical proposer:** $X_{dyn}=G_C-G_A$ was negative in all 48 cells, ranging from $-6.931$ to $-1.546$ mEh. Coherent dynamics did not beat residual + bounded two-hop EN selection.
- **Against the incoherent ensemble:** $X_{coh}=G_C-G_B$ was positive in 43/48 cells. This is a repeatable distribution/proposal difference, but it was not enough to overcome A.
- **Against phase scrambling:** $X_{phase}=G_C-G_E$ was positive in 5/48 cells only, from $-3.406$ to $+0.356$ mEh. This is not a robust coherence-specific advantage.
- **At fixed total budget:** the 50/50 A+C union beat A in 0/48 cells. Candidate-tail promotion occurred—many C selections had A-rank greater than B—but none of the matched C supports had lower energy than A’s supports.

The projected Hamiltonian and selected-space eigensolves passed their numerical checks (maximum recorded selected-space residual $4.55\times10^{-13}$ Eh). Stage 2b was a classical exact/Krylov mathematical-dynamics experiment: no quantum hardware, provider, emulator, Phase-B data, or full-CAS oracle was used.

The Stage 2b propagation support was frozen to the 1,000 core plus Arm A’s top 10,000 candidates. It tests whether dynamics can rank candidates more usefully within a broad classical-generated universe; it cannot establish discovery outside that universe.

## Programme disposition

- **Do not** scale this determinant-proposal dynamics to larger SCI cores on the current evidence.
- **Do not** promote it to emulator or physical hardware execution.
- Keep 2Fe–2S as the calibration problem and retain the classical residual/two-hop proposer as the baseline that a future proposal must beat.
- Reconsider only after a separately specified, prospectively evaluated method demonstrates repeatable energy improvement over the strong classical proposer, or complementary value at the same final determinant budget, under a fair resource comparison.

This decision leaves open other quantum roles and other problem instances. It says that the tested static RC-HSQD and finite-time determinant-proposal dynamics have not earned further scale-up on 2Fe–2S.
