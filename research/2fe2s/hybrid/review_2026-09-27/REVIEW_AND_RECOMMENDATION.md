**Recommendation: develop a classical selected-CI solver with an optional correlated quantum proposal step; keep 2Fe–2S as the calibration benchmark. The existing evidence does not yet identify a subproblem that needs Helios.**

Review date: 2026-09-27. Reviewed local branch tips `2fe2s` at `79b45f2c18a64c1abbcf00a426928160a3988de5` and `2fe2s-quantum` at `7c6befc1c171e8edd656de28d1378df8946d43bf`. Their common ancestor is `e3dc498`; the branches contain 24 and 17 distinct commits respectively. The quantum branch therefore does not contain the completed classical core-oracle study. Neither branch was checked out, merged, or modified by the review. This document and its adjacent audit are new working-tree files.

This is a research recommendation, not an executed experiment or a frozen preregistration. No provider calls, new quantum jobs, full-space solves, or accesses to server-side reference vectors were performed. The adjacent [artifact audit](artifact_audit.json) recalculates contrasts from committed result rows and checks saved circuit structure. It does not independently reproduce the underlying eigensolves.

**What the classical branch establishes**

The problem is CAS(30e,20o), with 15 alpha and 15 beta electrons. Its fixed-spin-projection dimension is choose(20,15)^2 = 240,374,016. Dense diagonalization is impractical, but the repository demonstrates that matrix-free full-space calculations and accurate DMRG are feasible with the available classical resources.

| Result | Energy / Eh | Interpretation |
|---|---:|---|
| Phase-B direct-spin-1 Davidson | −116.60560912042881 | Best fresh-verified explicit state; residual 9.8649e−8 Eh |
| Phase-A reproduction of QAT #239 | −116.60560912042631 | Same energy to practical precision; residual 6.9016e−7 Eh |
| Earlier direct-spin-0 replay | −116.60560899122787 | Independently checked variational state; residual 9.5242e−5 Eh |
| Block2 M=4000, persisted-state energy | −116.60560651330825 | About 2.607 µEh above Phase B; cycle-converged, final fresh-process replay absent |
| Block2 M=2000 | −116.60554090347244 | About 68.217 µEh above Phase B; checkpoint replays recorded |
| Orbital-optimized selected CI | −116.5789050364 | 53,158 determinants; much less accurate than the MPS/full-space states |
| Dice/SHCI exploratory run | approximately −116.52776413 | About 1.57 million determinants; memory-limited |

Evidence: [classical result inventory](../../RESULTS.md), [Phase-B report](../../../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md), and [DMRG guide](../../classical/BLOCK2_DMRG_LADDER.md).

The residual reduction in Phase B is meaningful numerical progress, but the 2.5e−12 Eh energy change is not a meaningful new chemical result. These are variational upper bounds, not a certified two-sided ground-energy enclosure. “Classical work is exhausted under the chosen production protocol” is reasonable; “this Hamiltonian is beyond classical computation” is contradicted by the results.

The completed 70-point core10/core12 study returned `NO_GO_CORE_SPLIT`. Its best energies, −116.4440460318 and −116.4456704210 Eh, are approximately 161.563 and 159.939 mEh above Phase B. Even the privileged core-selection procedure plus the tested environment expansions missed HI-VQE by about 160.636 and 159.012 mEh. Do not spend Helios resources on those frozen constructions. This rules out the tested core splits and expansion budgets, not every possible embedding method. [Final gate evidence](../../progress/2026-09-27-final/README.md).

Two historical provenance problems are resolved by separate evidence. The FCI/DMRG FCIDUMP hash difference is LF versus CRLF serialization. The quantum branch's `60910788…` RHF NPZ is a full-space orbital rotation of the Tracker Hamiltonian, established by the archived orbital matrix and forward/inverse tests. The old August mismatch report should not be treated as the latest verdict. Preserve the basis transformation because determinant identities and sampling supports are basis-dependent even when energies are comparable. [Line-ending reconciliation](../../../../results/2fe2s_hamiltonian_reconciliation/README.md), [orbital-unitary equivalence](../../../../results/qat_phase_b1_2fe2s2/reports/ORBITAL_UNITARY_EQUIVALENCE_REPORT.md).

**What the quantum branch establishes**

The earlier program includes actual H2 physical samples, classical recovery, and several negative attribution studies. It should not be described as having never used hardware. The B7 classical Dice-derived source beat G128 at K=10,000, and B9 reproduced exactly the same basis and energy as its baseline. This weakened the claim that quantum sampling supplied uniquely useful information. [B7 closeout](../../../../docs/qat_phase_b7/B7_FINAL_CLOSEOUT.md), [B8/B9 report](../../../../docs/qat_phase_b9/B8_B9_FINAL_REPORT.md).

The newer RC-HSQD-v1 experiment is entirely local/offline. It constructs a one-iteration ASCI core, compresses its external residual into aggregate features, samples alpha/beta sectors independently, forms joint candidates with a frequency-product decoder, and solves the augmented Hamiltonian classically. Its reproducibility strengths include frozen supports before energy evaluation, nested B budgets, common information/decoder rules, explicit residual acceptance, and independent replication seeds.

At K_C=1000, the core energy is −116.328942352818 Eh. All 200 saved projected solves report convergence; their largest recorded projected residual is 6.095e−13 Eh. None has a support shortfall. This is convergence inside the selected subspace, not convergence of the full problem.

Define X_Q as the coherent gain minus the better of the feature-spin-swap and dephased-Givens gains, paired by seed. Recalculation from all ten seeds gives:

| Novel joint determinants B | Mean X_Q / mEh | Sample SD / mEh | Positive seeds |
|---:|---:|---:|---:|
| 100 | −3.735 | 0.719 | 0/10 |
| 250 | −5.061 | 0.515 | 0/10 |
| 500 | −4.969 | 0.581 | 0/10 |
| 1000 | −5.088 | 0.527 | 0/10 |

These pooled figures are descriptive; retain the original three-seed primary and seven-seed replication separation for inference. At B=1000 the coherent mean energy is −116.3602047226 Eh, about 245.404 mEh above Phase B. A 31 mEh improvement over this weak core is not near a Tracker crossing. The positive K=100 engineering observation did not generalize. [Quantum-branch science report](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/results/residual_hsqd/k1000_v1/science/README.md).

**Additional findings from the implementation**

1. Every one of the 3,854 saved reference circuit specifications repeats the same layer twice. `build_rc_spec` sorts once, greedily chooses a disjoint matching, then resets `used` without changing the candidate order. Each circuit has five disjoint pairs, repeated twice, and the saved metadata reports support size 16. These distributions can be generated using independent classical draws. They do not require a quantum processor.
2. For a pair with one occupied endpoint, let p=sin²(theta/2). Repeating the coherent rotation gives swap probability 4p(1−p); the dephased two-step walk gives 2p(1−p). At the maximum score p=1/2, the coherent pair swaps deterministically. This explains the reduction from at most 32 to 16 supported configurations per reference. It is an analytic mechanism consistent with the saved data, not proof that this alone explains the energy disadvantage.
3. Simply inserting Jastrow phases while retaining the same isolated pair structure does not produce a large state space. Phases within a singly occupied pair act trivially through n_i*n_j=0; phases between pairs can entangle them but still leave at most 2^5 configurations unless later mixers connect different pairs. The proposed v2 must change the mixing topology as well as introduce phases.
4. Independent spin streams and the frequency-product decoder discard joint alpha/beta sample correlations. The classical CI solve can restore correlations within the selected space, but cannot restore determinants that never enter it. A joint sampler needs a decoder that preserves joint information, plus a marginal-product ablation.
5. The implementation uses two-qubit XX+YY-style mixers without Jordan–Wigner parity strings. For future overlapping/nonlocal mixers, decide explicitly whether this is an occupation-bit ansatz or a true fermionic orbital rotation. Validate signs against a fermionic reference before invoking Gaussian-simulation arguments. The easy simulation of the present disjoint-pair circuit is established directly and does not rely on that terminology.
6. Residual features cost roughly 188 seconds to build after core construction, including enumeration of 1,756,963 candidates. Restricting all mechanism controls to compressed features is legitimate for isolating coherence. However, a practical classical competitor should also be allowed to use the current core's residual rankings: they have already been computed. They are not hidden full-CAS information. Keep that stronger comparator in a separate, newly specified practical-efficiency benchmark; do not rewrite the frozen v1 protocol.

Primary code evidence: [sampler](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/chemistry/budget_sqd/residual_hsqd_sampler.py), [decoder](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/chemistry/budget_sqd/half_space_decoder.py), [runner](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/chemistry/budget_sqd/k1000_science_runner.py). The [v2 note](https://github.com/MonitSharma/quantum_chemistry/blob/7c6befc1c171e8edd656de28d1378df8946d43bf/research/2fe2s/hybrid/RESIDUAL_HSQD_V2_DESIGN.md) is a design, not an implementation or result.

**Tracker comparison checked during this review**

The retrieved [Tracker submissions dataset](https://raw.githubusercontent.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/main/data/variational-problems/submissions.json) contains HI-VQE and HCI for this Hamiltonian. Issue pages additionally contain submissions not present in that dataset. Keep those statuses distinct.

| Comparator | Energy / Eh | Gap above local Phase B / mEh | Status in retrieved sources |
|---|---:|---:|---|
| HI-VQE #114 | −116.6046821 | 0.927020 | Listed dataset entry; 40 qubits, 312 reported gates |
| HCI #187 | −116.605425 | 0.184120 | Listed dataset entry |
| DMRG #229 | −116.60547666 | 0.132460 | Open submission; not in retrieved dataset |
| Davidson #239 | −116.60560912042631 | effectively zero | Open submission; reproduced locally |

HI-VQE reports 394 s quantum and 41,652 s classical runtime, with 10,240 CPU cores; HCI reports 43,422.66 s with 4,480 cores. These are reported resources, not controlled same-machine speed comparisons. [Dataset](https://raw.githubusercontent.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/main/data/variational-problems/submissions.json). The DMRG submission reports 2,541 s on an M3 Pro; Davidson reports 32,746 s, 64 CPU threads, and a 512 GiB allocation. [DMRG issue](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/229), [Davidson issue](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/239).

A hybrid result below HI-VQE would improve the listed hybrid energy, but would not establish quantum advantage. It must also beat the corresponding classical continuation in a declared resource comparison. Refresh the dataset and issue status immediately before any future submission.

**The experiment I recommend**

Keep Hamiltonian preparation, orbital selection, the current CI core, feature extraction, candidate filtering, Hamiltonian assembly, diagonalization, and verification classical. Give the quantum device one prospective role: sample correlated configurations that improve a compact classical subspace more efficiently than the competing classical proposal methods.

The workflow is: build a classical core C; detect a budget-limited plateau; prepare simple reference determinants selected from C; apply a residual-informed correlated circuit; measure candidate configurations; augment C under a fixed candidate/space budget; rediagonalize classically; continue only if the incremental gain justifies the additional cost. A mixed ensemble of easy-to-prepare reference determinants avoids pretending that loading a large CI/MPS wavefunction is free.

Use two development tracks with different claims:

| Track | Purpose | Recommendation |
|---|---|---|
| 20-qubit v2 half-space | Validate non-Gaussian features, decoder choices, compilation, and noise robustness | Local development first; hardware only as an explicitly valued engineering demonstration |
| Joint 40-qubit sampler | Test whether cross-spin correlated proposals improve selected-CI efficiency | Preferred physics experiment if offline gates pass; still not a claim of classical intractability |

For the joint sampler, investigate spin-number-preserving mixing layers with different matchings, separated by density-density phases including alpha–beta couplings. Use multiple alternating blocks only when the measured utility survives their added cost/noise. Restrict parameters to a small, prospectively chosen family derived from the current classical core; separate training and held-out evaluation. Extend the feature artifact with cross-spin pair statistics if those drive the circuit, and expose the identical features to classical controls. Use joint-bitstring decoding as the primary joint experiment, with identical support caps and Hamiltonian screening for every proposer.

This still qualifies as a mostly classical hybrid calculation even if a sampling circuit uses all 40 spin-orbital qubits. Qubit coverage is different from assigning the eigensolver and optimization to the quantum processor.

There are two crucial limits. A 20-orbital, 15-electron single-spin circuit has only 15,504 number-conserving basis states, even after adding arbitrary density phases. The joint 40-qubit number sector has 240 million amplitudes; one complex128 vector occupies about 3.58 GiB before work buffers and simulation overhead. Both dimensions are much smaller than their unrestricted 2^n state spaces. Classical simulation time must be measured, but neither circuit size establishes hardness. General hardware noise can leave the number sector, so the compact noiseless simulator is not automatically a faithful noisy emulator.

Also, a recent preprint gives a polynomial classical algorithm for single-layer UCJ energy evaluation. It explicitly distinguishes that task from bitstring sampling and SQD postprocessing. Include relevant classical energy competitors without claiming that the paper proves every such sampler easy. [UCJ simulation paper](https://arxiv.org/html/2607.21337v1). HCI-HSQD offers a useful alternative to frequency-only pairing, but its published improvements are not a prediction for this repository. [HSQD paper](https://arxiv.org/abs/2602.01165).

**A staged execution plan**

1. Reconcile the two branches' evidence in a new experiment manifest. Pin the canonical Hamiltonian, RHF rotation, current code, orbital ordering, and historical no-go results. Preserve frozen v1 outputs. Independently replay M=4000 if using its checkpoint for quantitative diagnostics or sampling baselines.
2. Establish useful classical starting spaces. K=1000 remains a mechanism/debugging point. Prospectively benchmark stronger iterative ASCI/CIPSI cores at, for example, K=10,000 and 50,000, subject to solver preflight. Include the existing orbital-optimized representation as a separate candidate. Do not load full-CAS amplitudes into proposal design. Avoid increasing K automatically when a method fails.
3. Run local coherent v2, zero-phase, dephased, classical feature, and joint-versus-product decoder ablations. Compare against residual-ranked CIPSI/HCI continuation and a budgeted MPS sampler. The current core's full residual is permitted only in the separately declared practical comparator. If the small-core signal disappears on stronger cores, stop promotion.
4. Freeze one primary B, fresh seed panels, tolerances, and a meaningful minimum effect before the confirmatory run. Retaining B={100,250,500,1000} helps continuity. A proposed starting design is three development seeds followed by seven untouched replication seeds. Do not turn those development seeds into confirmatory evidence after tuning. Require positive paired held-out utility beyond numerical uncertainty, and check replication at a second B/core size.
5. Measure classical simulation difficulty directly. Compare exact fixed-number simulation, appropriate Gaussian limits, and tensor-network approximations against the same sampling/energy target. For a computational-benefit claim, show a region where the best practical classical alternative misses the declared target or costs more than the entire hybrid pipeline. More entanglement or more qubits alone is insufficient.
6. Compile and cost the exact surviving program. Record native two-qubit count, depth, reference-preparation overhead, postselection yield, package hash, software versions, and every reference circuit's share of the budget. A prospective raw-shot ladder is 1,024 → 4,096 → 16,384 total shots per replicate, distributed across a frozen reference ensemble; it is not that many shots per reference circuit. Select a maximum from the actual cost and utility forecast, not an assumed HQC conversion.
7. Validate noise and perform a limited hardware pilot only after promotion. Use separate batches with frozen settings; three batches of the chosen first science tranche would be a reasonable initial replication design. Report every attempted shot, invalid sample, dropped job, and batch result. Expand only under a predeclared gain-per-cost rule. These shot counts are proposals, not purchases or launch instructions.

The default Helios-1E documentation lists a 32-qubit statevector limit and recommends fewer than 28 qubits for practical emulation. Its stabilizer mode is not a general substitute for arbitrary-angle non-Clifford chemistry circuits. Consequently, the 20-qubit track fits the usual emulator path; a joint 40-qubit experiment needs local symmetry-aware simulation plus reduced-circuit noise validation, or a separately verified provider-supported simulation option. Do not assume that availability of a 98-qubit QPU means its emulator accepts a general 40-qubit statevector job. [Helios emulator documentation](https://docs.quantinuum.com/systems/user_guide/emulator_user_guide/emulators/helios_emulators.html).

Helios supports all-to-all connectivity and parameterized ZZ interactions, which fit density-density layers. Use compiled counts rather than raw ansatz counts. [Helios data sheet](https://docs.quantinuum.com/systems/data_sheets/Quantinuum%20Helios%20Product%20Data%20Sheet.pdf). Query the exact HUGR cost and set explicit per-program and campaign caps; provider documentation notes special care for multiple child programs. The existing costing script is a useful pattern but is tied to an old candidate manifest and must be adapted. No numerical HQC estimate is justified before compilation. [Helios costing](https://docs.quantinuum.com/systems/trainings/helios/getting_started/costing.html).

**What to measure and what success would mean**

For matched additions B, use X_Q(B)=E(C∪D_classical(B))−E(C∪D_quantum(B)); positive is better. Also test complementarity at equal final dimension: replace part of a classical B budget with quantum proposals and compare with all-classical B. Simply taking a larger union is not a fair complementarity test.

Maintain two scoreboards: energy improvement at matched candidate/subspace budgets, and energy or time-to-target at matched total resources. Charge the hybrid workflow for classical preprocessing, feature generation, circuit training/compilation, quantum execution, discarded shots, decoding, and diagonalization. Report queue time separately from compute time, and memory/core-hours alongside wall time. The classical-only arm may spend its saved QPU/preprocessing budget on better selection or a larger MPS.

Report the actual Rayleigh energy under the full canonical Hamiltonian, projected residual, selected-space size, number/spin checks, uncertainty across independent runs, and all postselection rates. Fixing N_alpha=N_beta establishes M_S=0, not a singlet; monitor S² or use an appropriate spin-complete/adapted selected space. Keep PT2-corrected estimates separate from variational entries. A small projected residual is not a full-space error bound.

The first scientific success is positive, replicated incremental utility on a strong core. A second success is crossing the listed HI-VQE energy with lower total resource use than competing classical pipelines. Quantum computational advantage is a further claim requiring evidence that the useful computation is classically difficult. If quantum is to be used only when necessary, the current 2Fe–2S evidence supports waiting at the offline gate. After a useful mechanism survives here, assess scaling on a larger problem such as 4Fe–4S only after its Hamiltonian, representation, and classical-baseline blockers are resolved.
