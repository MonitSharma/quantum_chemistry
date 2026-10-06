# [4Fe-4S] plan

Updated 6 October 2026 after the [pre-run experiments](prerun/README.md).
Quantum and hybrid work stays behind gate G4. Each phase starts when the gate
before it passes.

| Phase | Work | Gate to pass |
|---|---|---|
| P0 · done | Pre-run diagnostics E1–E6 on a laptop: orbital structure, broken-symmetry UHF, DMRG basis pilots, spin ladder, reduced models, CSF compactness. Best −327.21534 Eh (SU(2) DMRG, M = 400, ER-localized orbitals). | — |
| P1 · next | Server SU(2) DMRG in ER-localized orbitals, Fiedler order, M = 500 → 1,000 → 2,000. Two initial states (random singlet; broken-symmetry-guided). Retained MPS, final zero-noise one-site polish, fresh-process replay, resource log, nohup controller as for N2. | **G1**: retained-state energy ≤ −327.230 Eh; replay within 1e-9 Eh; S = 0 confirmed. |
| P2 | Orbital work and extrapolation: rotate to DMRG natural orbitals and split-localize them, genetic-algorithm ordering, M up to 4,000; energy against discarded weight with at least four points per orbital set. | **G2**: two independent orbital sets extrapolate to within 2 mEh. |
| P3 | Spin-basin map: lowest singlet started from each of the three Fe-pair broken-symmetry patterns; spin ladder S = 0–4 at M ≥ 1,000; compare with the literature BS1 and BS3 basins. | **G3**: ground basin identified and its gap to the next basin measured. |
| P4 | Selected-space truth curve, as 2Fe-2S Stage A: sample determinants and CSFs from the converged MPS, build selected spaces of 10⁶–10⁸, record energy against size. | **G4**: the space size that beats QAT TrimCI and the size that reaches 1 mEh of the DMRG limit are both known. |
| P5 | Quantum and hybrid design, only with the G4 size budget: choose a reduced model from E5-type tests, and run every sampler against matched classical controls. | — |

## Decisions recorded

- **Use ER-localized orbitals for all DMRG and selected-CI work.** Canonical
  RHF orbitals trap DMRG 390–1,000 mEh above the localized result at M = 400.
- **Drop canonical-orbital selected CI.** A single broken-symmetry UHF
  determinant (−327.0899 Eh) already beats the project's 10k-determinant
  TrimCI by 47 mEh.
- **Do not build a quantum model by freezing the sulfur ligands.** Freezing
  16 or 12 localized ligand orbitals costs 0.81 or 0.37 Eh (E5, converged);
  natural-orbital freezes are unconverged upper bounds and need a server test.
- **Report the spin basin with every energy.** Broken-symmetry patterns
  differ by up to 6 mEh, comparable to the literature BS1/BS3 split.
- **Optional:** after G1, a replayed DMRG energy below −327.175 Eh could be
  submitted to the Quantum Advantage Tracker as a classical entry. That is a
  team decision, not an automatic step.

## Resource guide

Laptop measurements (block2 SU(2), 36 sites): M = 400 peaks at 7.5 GiB and
takes 8.5 min per four sweeps on 10 threads. Time grows roughly as M³, so
M = 1,000 is about 2 h per four sweeps on one 18-core NUMA node. Memory at
M = 2,000 is uncertain (60–120 GiB estimated); P1 measures it at M = 1,000
before committing a node. P1 should wait until the 6 October N2 and 2Fe-2S
campaigns release their NUMA nodes.
