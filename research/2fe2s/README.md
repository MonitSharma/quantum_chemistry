# 2Fe-2S

New work uses the shared `main` branch, with this folder as the programme entry point. See the [server guide](../../docs/server/SMU_SERVER_ACCESS.md) and [latest strategy review](../../docs/STRATEGY_REVIEW_20261005.md).

Current update (2026-10-02): the [zero-HQC follow-up](../../results/2fe2s_zero_hqc_gate_20261002/README.md)
completed with validated sampling and no accepted crossing. The current design
is the [Helios-1 joint correlated sampler plan](quantum/HELIOS_1_TRANSFER_PLAN.md),
aimed at transfer to 4Fe–4S without exact-wavefunction circuit inputs.
It is not hardware ready. [Current plots](figures/README.md) show raw diagnostics.

## Product-space truth curve — 6 October 2026

**Ideal string selection in natural orbitals passes the HI-VQE entry at 7,000 strings per
spin** (−116.6047286 Eh, 4.9×10⁷ determinants, 0.047 mEh below HI-VQE) and reaches 0.12 mEh of
the Phase-B record at 10,000. A blind classical ladder (no knowledge of the answer) is still
0.110 mEh above HI-VQE at 9,000 strings, and the same ideal selection in canonical orbitals is
11.5 mEh above it at 7,000. Any sampler therefore has a 7,000-string target and Stage B as its
matched control. The run read the tracker FCIDUMP copy with SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; its energy check against
the Phase-B vector passed, so it is the same Hamiltonian as `e95634a8…` below.
[Full table and logs](../../results/server_campaigns_20261006/README.md).

## A. What is the problem?

This is an open-shell electronic-structure benchmark with:

- 30 active electrons;
- 20 spatial orbitals;
- 40 spin orbitals;
- `MS = 0`, with 15 alpha and 15 beta electrons.

In the `MS=0` determinant sector,

`dim(H_MS=0) = choose(20,15)^2 = 240,374,016`.

That is large enough to make ordinary dense diagonalization impossible, while still being tractable for carefully configured matrix-free FCI on the available HPC system. Strong correlation means that important determinants are spread across many excitation ranks, so a compact approximation can miss chemically important support even when its energy looks plausible.

## B. Benchmark definition

| Property | Value |
|---|---|
| Hamiltonian ID | `2fe_2s_30e_20o` |
| NORB | 20 |
| NELEC | 30 |
| Nalpha, Nbeta | 15, 15 |
| FCIDUMP SHA-256 | `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414` |
| QAT snapshot commit | `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1` |

## C. Current answer

The project retains multiple distinct full-space states. The project direct-spin-0 certificate remains at `−116.60560899122787 Ha` with residual `9.5242e−5 Ha`. The exact-hash QAT issue #239 Phase-A reproduction is a separate `direct_spin1` vector at `−116.60560912042631 Ha`, residual `6.9016e−7 Ha`. Controlled Phase B continued from that frozen vector and produced the current lowest independently rechecked Rayleigh value:

| Quantity | Phase B value |
|---|---|
| Rayleigh energy | **`−116.60560912042881 Ha`** |
| Difference vs Phase A | `−2.5011e−12 Ha` (`−0.002501 nEh`; very small) |
| Residual | `9.8649e−8 Ha` (about 7× lower than Phase A) |
| Variance | `9.7316e−15 Ha²` |
| Norm² | `0.9999999999999993` |
| RDM/direct difference | `3.98e−13 Ha` |
| ⟨S²⟩ | `5.96e−11` |
| Solver / target | Solver not converged; `1e−8 Ha` residual target not reached |
| Terminal vector | Server-side; SHA-256 `1afb972c…` |

The vector is a one-sided variational upper bound, not an exact eigenvalue or two-sided FCI enclosure. Phase B completed two 32-update B64 blocks, then eight updates of block 3 before PySCF reported a linearly dependent trial subspace; a fresh restart produced zero updates. The workflow stopped safely. B96 was not run because neither two consecutive completed stall candidates nor the four-block cap had been reached. See the [Phase B closeout report](../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md).

## DMRG and quantum bridge

The MPS ladder is a classical representation study on the pinned QAT FCIDUMP.
It is a useful reference for quantum-sampling and SQD proposal utility, but it
is not a quantum result. M=4000 completed a 10-sweep, two-cycle-converged run;
its terminal result and the Hamiltonian line-ending reconciliation are
summarized in the [Block2 ladder guide](classical/BLOCK2_DMRG_LADDER.md). The
exploratory dynamical proposal study and matched-control requirements are in the
[Dynamical SCI v1 protocol](hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md); the former
[quantum sentinel plan](hybrid/QUANTUM_SENTINEL_PLAN.md) is historical for this
experiment. The [closing plan](CLOSING_PLAN.md) sets out the route to a two-sided
energy enclosure and a hybrid entry. The [Helios core-embedding
plan](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md) is historical; its tested core10/core12
oracle failed the energy gate. Use the current joint-sampler design above.

## D. What methods did we try?

| Method | Best energy (Eh) | Scale | Outcome |
|---|---:|---|---|
| Phase B `direct_spin1` Davidson | **`−116.60560912042881`** | Full 240M-determinant CAS | Best rechecked Rayleigh state; residual `9.8649e−8 Ha`; safely stopped on linear dependence before target |
| Phase A / QAT issue #239 | `−116.60560912042631` | Full CAS | Exact-hash reproduction; frozen vector unchanged |
| Project `direct_spin0` FCI | `−116.60560899122787` | Full CAS | Independent replay; residual `9.5242e−5 Ha` |
| DMRG / Block2 | `−116.6056065133` | M=1000→2000→4000 | M=4000 cycle-converged after 10 sweeps; final checkpoint not independently replayed; see the [MPS ladder](classical/BLOCK2_DMRG_LADDER.md) |
| OrbOpt selected CI | `−116.5789050364` | 53,158 determinants | Converged selected space; superseded by full-space results |
| Dice / SHCI | `−116.5277641310` | 1,573,366 determinants | Memory-limited |
| BUDGET-SQD recovery | `−116.4213899080` | K=25,000 | Negative support/recovery result |
| HI-VQE | `−116.6046821` | External QAT reference | Comparison point, not our result |

## E. What did we learn?

- Full CAS is tractable on the available CPU/HPC configuration. The Phase B residual is materially smaller, but the eigensolver target remains open after a linear-dependency stop.
- Orbital optimization can substantially improve compact selected spaces.
- Near-Gaussian and fixed-budget samplers missed important correlated support.
- Strong classical controls exceeded the apparent sampling advantage.
- 2Fe-2S is now primarily a ground-truth calibration system for new algorithms.

## F. Evidence

- [Canonical status](../../results/project_state/CANONICAL_STATUS.json)
- [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json)
- [Execution manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json)
- [Orbital-optimization report](../../docs/residual_phase2/RESIDUAL_PHASE2_FINAL_REPORT.md)
- [Dice export manifest](../../results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json)
- [Campaign closeout](../../docs/BUDGET_SQD_2FE2S_FINAL_QAT_CAMPAIGN_REPORT.md)

For the research plan, reproduction instructions, and lane summaries, see [STATUS.md](STATUS.md), [METHODS.md](METHODS.md), and [REPRODUCE.md](REPRODUCE.md).

## Curated primary figures

- [Historical sampler closeout and matched controls](figures/sampler_closeout.png)

These figures are the programme-level visual summary; regenerate them with `python scripts/reporting/generate_2fe_primary_figures.py`. Use `--only-energy-ladder` to update just the method comparison. The larger historical plot inventory remains archived in its original result directories.

- [Energy ladder](figures/energy_ladder.png)
- [Best local quantum-sampled recovery](figures/quantum_best_result.png)
- [Convergence toward the best verified full-space CI value](figures/convergence_to_final_energy.png)
- [Phase B residual and Rayleigh trajectory](figures/davidson_phase_b_progress.png)
- [Phase B wall time and memory by block](figures/davidson_phase_b_block_resources.png)
- [DMRG error versus discarded weight](figures/dmrg_discarded_weight.png)
- [Representation size versus energy error](figures/representation_size_vs_error.png)
- [Recorded resources versus achieved error](figures/resources_vs_error.png)


## Zero-HQC core-embedding gate — final result

The classical oracle-ceiling study tested whether a frozen 10- or 12-orbital core, expanded with selected environment excitations, could approach the existing 2Fe–2S hybrid reference. The Stage-1 grid is complete (35 points each for core10/core12) and returned **`NO_GO_CORE_SPLIT`**. The best energies are 161.563 and 159.939 mEh above the Phase-B reference; neither passed the HI-VQE threshold. No quantum provider or hardware was used.

Start with the [final report](CORE_ORACLE_PROGRESS.md), which links the plots, all 70 point records, and the machine-readable gate decision. See also the [core-embedding plan](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md) for the gate logic and constraints.
