# Quantum programme: where we are and what comes next

Last updated **6 November 2026 (Singapore time)**.

**Resumed with user authorization on 6 November.** Validation and representation fixes passed 20 regression tests. The bounded low-shot reconstruction
campaign is ready for detached server execution. The latest execution record and gates are in
[the hybrid campaign plan](HYBRID_CAMPAIGN_20261106.md). Historical results below remain unchanged.
The current hardware allocation is **15,000 HQC**: at most 500 for an evidence-gated pilot,
then at most 2,500 additional for replicated follow-up, with 12,000 reserved pending measured results.
This supersedes the older hardware envelopes; it does not allocate emulator credits.

## In one paragraph

Classical results provide useful references, but baseline convergence and resource comparisons remain open.
For 2Fe–2S we also have a full-space reference for validation. We now want to find out whether the Helios quantum computer can add
something useful. The plan is to use it as a **sampler**: it prepares a quantum state and is measured
many times, and each measurement gives one electron configuration (a determinant). A classical computer
then solves the chemistry exactly inside the set of configurations collected. The question is whether
the quantum samples, possibly helped by machine learning, find a better set of configurations than
classical methods can at the same cost. Before spending any quantum credit, we are building and checking
the classical half of that pipeline. That is Phase 0.

## What we hope to achieve

Three separate results, which we will always report separately:

1. **Best hybrid energy.** The lowest checked energy on the exact 2Fe–2S, N₂ and 4Fe–4S Hamiltonians,
   with spin and convergence verified. For 2Fe–2S, the stated target is to beat the recorded HI-VQE
   minimum (approximately −116.604779 Eh in the current Table 3) with a genuine singlet, after auditing Hamiltonian equivalence. Earlier values below are historical.
2. **Best prepared quantum state.** How good the state actually run on Helios is.
3. **A demonstrated quantum contribution.** The headline result we are after: a reproducible case where
   adding Helios samples beats an equally strong classical-only workflow at the same total cost.
   This is the one that would make the work stand out.

Order of molecules: **2Fe–2S first.** It is the only one where we know the exact answer and can simulate
any circuit exactly on the server. Then **N₂**, to test whether recipes carry across the bond curve. Then
**4Fe–4S**, the flagship hardware target.

## What we did on 4 November

| Step | Result |
|---|---|
| Checked the external proposal against the code | Its claims hold. The current circuits were never trained on energy, and circuit "C" is mathematically the same as circuit "A" with doubled angles, so it should be retired. |
| Wrote the plan | [QUANTUM_PROGRAMME_PLAN.md](QUANTUM_PROGRAMME_PLAN.md): 4 phases, each ending in a pass/fail gate. |
| **WP0.1 Teacher packages** | Five stored 2Fe–2S wavefunctions are now packaged with hashes, orbital and bit-order metadata. All five reproduce their recorded energies in a fresh process. **Gate passed.** |
| Found why earlier 2Fe states failed the spin test | None of the earlier selected spaces was "spin complete". A spin-complete space contains every way of arranging the unpaired electrons' spins. Without it, an exact singlet cannot be represented. |
| **WP0.2 Spin completion, counts** | Making a space spin complete multiplies its size by about 2–3. The solves that tested it finished overnight (below). |
| **WP0.3 Teacher-sampling control, counts** | Even perfect sampling of the exact answer finds few distinct configurations: 10 million shots find about 244,000. Spin completion supplies most of the missing weight. Any quantum circuit must beat this baseline. |
| Committed and synced | Commit `a34d09a` is on GitHub `main`, and the server checkout `quantum_chemistry_main` is at the same commit. |

No quantum credit (HQC) has been spent.

## What we learned overnight (5 November)

All three server jobs finished between 22:13 and 02:12 and every solve converged. Details are in the
[Phase 0 records](../results/phase0_20261104/README.md).

1. **The spin problem is solved.** Every spin-complete space gave an exact singlet (⟨S²⟩ ≈ 10⁻¹⁷) that is a
   true solution of the physical Hamiltonian, and each one reproduced in a fresh process to 4×10⁻¹³ Eh.
   These are the **first retained 2Fe–2S states that pass the full Stage 1 gate.** WP0.2 passed.
2. **Spin safety has a small, shrinking cost.** At equal size, the spin-complete space is 0.57 mEh higher than
   a plain space of 2.7 million configurations, 0.14 mEh at 7.8 million and 0.02 mEh at 24 million. The plain
   spaces are lower only because they are not singlets.
3. **How good a spin-safe space can get.** With configurations chosen using the exact answer, 7.8 million
   gives 0.67 mEh below HI-VQE and 24 million gives 0.90 mEh below HI-VQE, only 0.03 mEh above exact.
   Because the exact answer was used to choose them, this is a ceiling, not a claim.
4. **Sampling alone is not enough.** Perfect sampling of the exact answer, with spin completion, reaches only
   2.9 mEh above exact at 10 million shots: still **2.0 mEh short of HI-VQE.** Taking the best configurations
   directly does better at the same size (1.15 mEh above exact). So any quantum workflow also needs a
   classical step that grows the sampled set using the Hamiltonian. A circuit that only copies its teacher
   cannot beat this.

## What we learned on 5 November (day)

1. **A much faster solver.** Storing only the couplings that exist inside the chosen space made solves
   50–540× faster with identical answers, for spaces up to about 5 million configurations.
2. **The spread between sampling seeds is tiny.** At 10 million shots, ideal sampling lands 2.94 mEh above
   exact, with a standard deviation of 0.0075 mEh over 5 seeds.
3. **Growing the set with the Hamiltonian ("Arm A") is worth far more than extra shots.** From 10⁵ ideal shots
   it reaches 1.31 mEh above exact at 2.27 million configurations. Sampling alone needs 100 times more shots
   to reach only 2.94 mEh.
4. **The orbitals decide everything.** In the original (canonical) orbitals, every cheap classical start
   (Hartree–Fock, or DMRG at M = 50–200) slides into a wrong state about 73 mEh above exact. In natural
   orbitals from a fresh DMRG at M = 500 (3.5 minutes, no exact answer used), even a single determinant grows
   into the right answer.
5. **A classical singlet below HI-VQE.** In those orbitals, Arm A at 7.85 million configurations gives
   −116.6053717 Eh: 0.24 mEh above exact and **0.69 mEh below the recorded HI-VQE value**. It passes every
   check, including independent replay, and took about 2 hours on one node. No quantum samples were used.
6. **What this means for the quantum side.** With good orbitals, the classical route finds the same
   configuration set from almost any start. For the tested 2Fe–2S recipe and sizes, changing the starting set supplied little gain. Its chances are in smaller final spaces, in N₂ and 4Fe–4S (where the exact-residual
   shortcut used here is unavailable), and in cases where cheap orbitals are wrong.

## Status

**Resumed: see the dated hybrid campaign record for live job receipts and status commands.**

| Item | Where it is |
|---|---|
| Code, records, docs | GitHub `main` at `96f7230`; server checkout `~/quantum_chemistry_main` at the same commit |
| Large vectors (not in git) | Server `~/phase0_scratch/out/` (1.2 GB total), including the 7.85-million-configuration state in `arm_a_record/`; hashes are in the committed records |
| Logs | Server `~/phase0_scratch/logs/` |
| Quantum credit spent | 0 HQC |

## Historical resume guidance

1. Check the server is free: CPU, memory per NUMA node, and running jobs (see the [server access guide](../docs/server/SMU_SERVER_ACCESS.md)).
2. Run from the committed checkout (`~/quantum_chemistry_main`) rather than the scratch copies. Then results trace
   to a commit. The scratch copy `~/phase0_scratch/repo2` matches commit `96f7230` and can be removed.
3. Resource guide from Phase 0. One 2Fe–2S Arm A run up to 2.3 million configurations needs one NUMA node
   (18 threads, about 45–63 GiB, 20–30 min). The 7.85-million run took 2 h at 66 GiB peak. Run one large job per node.
4. Pick up the next step from the decisions below.

## Checklist

### Phase 0: build and check the classical half (0 HQC)
- [x] Plan written and checked against the code
- [x] WP0.1 teacher packages for 2Fe–2S, gate passed
- [x] WP0.2 spin-completion code and size measurements
- [x] WP0.2 solves finished; **singlet gate passed**, with fresh-process replay
- [x] WP0.3 sampling-control code and counts
- [x] WP0.3 control energies at 10⁵ / 10⁶ / 10⁷ shots (one seed)
- [x] Phase 0 README updated with final numbers. The code that ran is byte-identical to commit `a34d09a` plus the replay script.
- [x] Faster solver for sparse spaces (`detlist` backend): 50–540× faster on the controls, identical energies,
  every matrix element checked against PySCF. It covers spaces up to about 5 million configurations; larger
  spaces use the old full-grid solver automatically.
- [x] Control energies for seeds 1–4: the spread is tiny (0.0075 mEh standard deviation at 10⁷ shots). The bar a
  circuit must beat at 10⁷ shots is 2.94 mEh above exact.
- [x] Arm A expansion machinery: score outside configurations with the Hamiltonian and grow in spin-safe steps.
  From a good starting set (10⁵ ideal shots of the exact answer) it reaches 1.31 mEh above exact at 2.27 million
  configurations. Sampling alone needs 100 times more shots to reach only 2.94 mEh.
- [x] Tried a deployable start from cheap DMRG (M = 50–200, under 1 minute each). It fails the same way as a
  single determinant: everything lands about 73 mEh above exact, on a different electronic state. The cheap
  starts hold only 1–9% of the true ground state, because in the original (canonical) orbitals the true state
  is extremely spread out.
- [x] Deployable Arm A with DMRG natural orbitals: **works.** A fresh DMRG at M = 500 (3.5 min) gives orbitals
  almost identical to the exact ones. Arm A in that basis reaches 1.28 mEh above exact at 2.27 million
  configurations in about 20 min, without the exact answer. That is 0.35 mEh short of HI-VQE and better than
  every sampling result so far.
- [x] **Deployable singlet below HI-VQE.** At 7.85 million configurations the energy is −116.6053717 Eh: 0.24 mEh
  above exact and **0.69 mEh below the recorded HI-VQE value**. It is a clean singlet, replayed independently,
  built without the exact answer, and took about 2 hours on one server node. It is purely classical. It becomes
  the bar for the quantum arms. Calling it a record still needs the Stage 0 audit of how HI-VQE was defined.
- [ ] Stage 0 audit of the HI-VQE comparison (Hamiltonian, spin, energy definitions), so the comparison can be
  stated firmly
- [ ] Teacher packages for N₂ and 4Fe–4S (convert the stored DMRG states)

### Phase 1: train real circuits in exact 2Fe–2S simulation (0 HQC)
- [ ] Energy-trained one-layer UCJ circuit, replacing the untrained A/B/C probes
- [ ] Spin-preserving circuit (spin-free rotations plus Jastrow on a singlet reference)
- [ ] Compressed-and-compiled teacher state at several gate budgets
- [ ] Compare orbital bases (localized, natural, preparation-oriented)
- [ ] Free Helios cost quotes for each candidate
- [ ] **Gate:** a circuit beats the sampling control and the blind classical ladder at equal size, in ≥ 4 of 5 seeds

### Phase 2: machine-learning proposals (0 HQC)
- [ ] Cluster-aware recovery on existing samples
- [ ] Small joint generative proposer, compared with the existing residual ranker
- [ ] Transformer only if the small model shows a reproducible gain
- [ ] **Gate:** beats the residual baseline on held-out seeds and geometries

### Phase 3: the four-arm experiment (emulator, then Helios)
- [ ] Arms A–D in exact simulation: classical alone, plus ML, plus quantum, plus both
- [ ] Freeze the acceptance thresholds before any hardware run
- [ ] Emulator run of the finalist
- [ ] Helios pilot (≤ 100 HQC), then three batches (≤ 200 HQC each), **only with your explicit go-ahead**

### Phase 4: later pilots
- [ ] Small coherent-correction (2–4 state) experiment on 2Fe–2S
- [ ] Mixed-estimator pilot on 2Fe–2S

## Decisions that will come to you

- **On resume:** the classical route has beaten the recorded HI-VQE value on 2Fe–2S by 0.69 mEh with a verified
  singlet. The next choices are:
  (a) the Stage 0 audit, to turn "below the recorded HI-VQE comparison" into a firm statement. This is mostly
  reading and checking files, so it needs little server time;
  (b) Phase 1, with circuits aimed where this classical route is weak: smaller final spaces, N₂ and 4Fe–4S
  (where the exact-residual trick is unavailable), and cases where cheap orbitals are wrong.
  The recommendation is (a) first, because it is cheap and settles the headline claim.
- After Phase 1: which circuit family to carry forward, based on cost quotes.
- Before Phase 3 hardware: approval to spend HQC. The existing ceilings are 1,000 hardware and 5,500 emulator HQC.

## Words used here

- **Determinant / configuration:** one specific arrangement of electrons in orbitals. One quantum measurement gives one.
- **Teacher:** a stored classical wavefunction used to train or judge quantum methods.
- **Oracle lane / deployable lane:** results that used the exact answer (useful for diagnosis only)
  versus results that did not (these can support claims).
- **Spin complete:** the configuration set contains every spin arrangement of its unpaired electrons.
  This is needed for a clean singlet.
- **Residual:** how far a computed state is from being an exact solution in its space. Smaller is better.
- **Gate:** a pre-agreed pass/fail test at the end of a step. If it fails, we stop and record it.
- **HQC:** Helios quantum credits.
