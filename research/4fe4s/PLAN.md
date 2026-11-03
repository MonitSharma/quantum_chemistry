# [4Fe-4S] plan

Updated 6 October 2026 after the [pre-run experiments](prerun/README.md).
Quantum and hybrid work stays behind gate G4. Each phase starts when the gate
before it passes.

| Phase | Work | Gate to pass |
|---|---|---|
| P0 · done | Pre-run diagnostics E1–E6 on a laptop: orbital structure, broken-symmetry UHF, DMRG basis pilots, spin ladder, reduced models, CSF compactness. Best −327.21534 Eh (SU(2) DMRG, M = 400, ER-localized orbitals). | — |
| P1 · done (G1 passed 7 Oct) | Server SU(2) DMRG in ER-localized orbitals, Fiedler order, M = 500 → 1,000 → 2,000. Two initial states (random singlet; broken-symmetry-guided). Retained MPS, final zero-noise one-site polish, fresh-process replay, resource log, nohup controller as for N2. | **G1**: retained-state energy ≤ −327.230 Eh; replay within 1e-9 Eh; S = 0 confirmed. |
| P2 · P2b done at M = 1,000; lane A M = 3,000 done (9 Oct) | Orbital work and extrapolation: rotate to DMRG natural orbitals and split-localize them, genetic-algorithm ordering, M up to 4,000; energy against discarded weight with at least four points per orbital set. | **G2**: two independent orbital sets extrapolate to within 2 mEh. |
| P3 · G3 met at M = 1,000 (7 Oct) | Spin-basin map: lowest singlet started from each of the three Fe-pair broken-symmetry patterns; spin ladder S = 0–4 at M ≥ 1,000; compare with the literature BS1 and BS3 basins. | **G3**: ground basin identified and its gap to the next basin measured. |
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
- **Report the spin basin with every energy.** P3 found Fe1–Fe2 / Fe3–Fe4 lowest,
  with the other pairings 2.4 and 5.1 mEh higher at M = 1,000; every later run is
  ordered for, and checked in, that basin. The ordering is provisional (3 Nov): lane A
  in the same coupling is 7.4 mEh below the P3 run at M = 1,000, so run-to-run spread
  exceeds the gaps.
- **P2 was stopped and rerun (7–8 October).** The first split-natural-orbital run sat
  12.4 mEh above lane A at every M, consistent with a different basin; it was stopped at
  M = 2,000 and rerun as P2b with the ground-basin ordering. Lane A reached
  M = 3,000 on 9 October (−327.2395754 Eh, replayed), the fourth extrapolation point.
- **Optional:** after G1, a replayed DMRG energy below −327.175 Eh could be
  submitted to the Quantum Advantage Tracker as a classical entry. That is a
  team decision, not an automatic step.

## Resource guide

Measured on the server (P1, 18 threads per lane): M = 1,000 took 1.1 h and 42 GiB; M = 2,000
took 6.7 h and 160 GiB. Memory grows about as M², so M = 3,000 needs roughly 360 GiB (several
NUMA nodes) and M = 4,000 about 640 GiB, more than the server's 503 GiB. P2 therefore relies
on better orbitals and extrapolation up to M = 3,000.

Laptop pre-run, for comparison: M = 400 peaked at 7.5 GiB and took 8.5 min per four sweeps on
10 threads. The laptop estimate of 60–120 GiB at M = 2,000 was low; the server measured 160 GiB.
