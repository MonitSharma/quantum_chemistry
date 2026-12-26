# [2Fe–2S] · CAS(30e,20o)

> **Preprint PDF:** [`docs/manuscript/paper.pdf`](../../docs/manuscript/paper.pdf) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>

**2Fe–2S is solved classically and now serves as ground truth.** The project holds a full-space
variational vector at **−116.60560912042881 Eh** (residual 9.9×10⁻⁸ Eh), 0.93 mEh below the
Quantum Advantage Tracker (QAT) HI-VQE entry and 0.18 mEh below QAT HCI. With that vector, the
project measured how large a selected product space must be to reach the tracker's numbers, and
which classical control any sampler has to beat.

**Published hybrid results (checked 13 November 2026).** The best HI-VQE value is
**−116.604779 Eh** (case 1.3 in Table 3 of [arXiv:2601.06935v2](https://arxiv.org/abs/2601.06935v2), Qunova + RIKEN; 50,000 shots,
63.9 M determinants), 0.830 mEh above exact. It is 0.097 mEh below the QAT entry, which is
case 1.2 of the same table. The paper's CASCI reference, −116.605609 Eh, equals our full-space
vector, so both use the same Hamiltonian. HI-VQE reports no ⟨S²⟩. IBM/RIKEN SQD on this
Hamiltonian is about 152 mEh above exact. Our deployable classical Arm A singlet (−116.6053717 Eh,
7.85 M determinants) is 0.593 mEh below the best HI-VQE value. The full list is in
[QUANTUM_COMPETITION.md](../QUANTUM_COMPETITION.md). The tables below still measure against the QAT entry.

**28 November 2026 Project-Verified Hybrid Singlet Record (0 Real QPU).** Combining Core-Optimized Orbitals (`coo_from_dmrg_no`, warm-started from deployable DMRG `M=500` NOs) with real 40-qubit `Helios-2E` `QSystemErrorModel` shots and spin-complete Arm A expansion reaches **`−116.60558238 Eh`** at **`10.0 M` determinants** (`4.16%` of FCI) — **`+26.74 µEh` above exact FCI**, `<S²> = 2.39×10⁻¹⁷`, physical residual `9.82×10⁻⁹ Eh`, independently replayed on SMU (`ΔE = −1.28×10⁻¹³ Eh`). It beats QAT HCI by `0.157 mEh`, HI-VQE (`−116.604779 Eh`) by `0.803 mEh` (`6.39×` smaller space), and BS-SQD (`−116.603964 Eh`) by `1.618 mEh` (`21×` smaller space). On **real `Helios-1` hardware** (Track A2, Dec 1, 2026, job `81865ee4-9afe-4f03-8151-628749019d2a`, `317.90 HQC` within the permanent `30 jobs = 5,073.44 HQC` cap; `0` new real HQC), our 40-qubit zero-ancilla `S+H` Y-quadrature circuit detected coherent phase interference at **`5.68σ`** (`2 Im = +0.1180 ± 0.0208`, `72.5%` visibility, `99.40%` core survival). Reports: [M1 Transition Audit](MILESTONE1_DMRG_TRANSITION_AUDIT.md) · [M2 Helios-2E Calibration](MILESTONE2_HELIOS2E_MPS_CALIBRATION.md) · [M3 COO vs DMRG-NO](MILESTONE3_COO_VS_DMRG_NO.md) · [M4 Spin-Adapted QRE & Mixed Estimator](MILESTONE4_SPIN_ADAPTED_QRE_REPORT.md) · [Track A Real Hardware Cert](../../results/audits/track_a_real_helios1_CERT.md) · [Certificate](../../results/audits/2fe2s_m4_part_b2_hybrid_singlet_CERT.md).

## Error against space size, every route on one axis (figure updated 28 November 2026)

![2Fe-2S error against determinant count](figures/current/fe2s2_truth_curve.png)

*Energy above the full-space answer (−116.60560912 Eh) against determinants in the variational
space. Bold blue plus (2026-11-28): project-verified deployable COO + noisy `Helios-2E` singlet at
−116.60558238 Eh (+0.0267 mEh, 10.0 M determinants, ⟨S²⟩ = 2.4×10⁻¹⁷). Dark blue circles: Phase 0
Arm A in DMRG M = 500 natural orbitals, ending at −116.6053717 Eh (+0.24 mEh, 7.85 M determinants).
Grey dashed: Arm A from canonical orbitals. Green: Stage B blind product-space ladder. Open symbols:
Stage A oracle selections (ceilings, not methods). Orange: HI-VQE. Vermilion: BS-SQD. Dotted: QAT HCI.
Data: [`figures/current/fe2s2_truth_curve.csv`](figures/current/fe2s2_truth_curve.csv).*

| Strings per spin | Determinants | Stage A, natural orbitals (Eh) | − HI-VQE (mEh) | Stage B, blind ladder (Eh) | − HI-VQE (mEh) |
|---:|---:|---:|---:|---:|---:|
| 5,000 | 2.5×10⁷ | −116.6026455762 | +2.037 | −116.5953264994 | +9.356 |
| 7,000 | 4.9×10⁷ | −116.6047286209 | **−0.047** | −116.6012855729 | +3.397 |
| 8,000 | 6.4×10⁷ | −116.6051325989 | −0.450 | — | — |
| 9,000 | 8.1×10⁷ | — | — | −116.6045719285 | +0.110 |
| 10,000 | 1.0×10⁸ | −116.6054888024 | −0.807 | — | — |

- **Size target:** ideal selection passes HI-VQE at 7,000 strings per spin (49 million
  determinants) and reaches 0.12 mEh of the record at 10,000.
- **Orbitals first:** the same ideal selection in canonical orbitals is still 11.5 mEh above
  HI-VQE at 7,000 strings (47.8 mEh at 3,500).
- **Matched control:** the blind ladder is 0.11 mEh above HI-VQE at 9,000 strings. A quantum or
  learned sampler shows value only if it beats this ladder at equal size.

The runs read the tracker FCIDUMP copy `tracker_2fe2s_30e_20o_canonical.fcidump` (SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`); Stage A's check against
the Phase-B vector energy passed (−116.605609120429 Eh), so it is the same Hamiltonian as the
`e95634a8…` file below. Full table, timings and logs:
[server campaign records](../../results/server_campaigns_20261006/README.md). Workers:
`scripts/server/fe2s_exact_truncation.py`, `fe2s_control_ladder.py`.

**Retained vectors and physical replay (4 November 2026).** Stage A was rerun at 7,000 and
10,000 natural-orbital strings with and without the spin penalty, keeping every vector and
replaying it in a fresh process and in the full space with PySCF (agreement 3×10⁻¹² Eh or better).
The penalized vectors reproduce the table above but are not physical eigenvectors (physical
projected residual 1.3–3.7×10⁻³ Eh); the unpenalized solves converge (9×10⁻⁹ Eh) and are
0.002–0.034 mEh lower, with ⟨S²⟩ 0.030 and 7.8×10⁻⁴. **No product-space state meets the singlet
gate** (residual < 10⁻⁷ Eh with |S²| < 10⁻⁵), so the 7,000-string crossing is an energy statement,
not a singlet result. [Records](../../results/server_campaigns_20261104/README.md) ·
replay tool `scripts/server/fe2s_replay_vector.py`.

**SBD eigensolver validated (8 October 2026).** The RIKEN SBD tensor-product-basis solver, the
diagonalizer in IBM's C++ SQD workflow, was built on the server and reproduces the project solver
to 3.9×10⁻¹² Eh on the 2,000-string space (4×10⁶ determinants). The lowest state of that space is
spin-mixed (⟨S²⟩ = 2.46, 4.6 mEh below the singlet value), so unpenalized SQD/SBD energies at
modest sizes need ⟨S²⟩ reported with them. [Validation record](../../results/sbd_validation_20261008/README.md).

Earlier sampling studies are summarized below: the [zero-HQC follow-up](../../results/2fe2s_zero_hqc_gate_20261002/README.md)
closed without an accepted crossing, and the [Helios-1 joint sampler plan](quantum/HELIOS_1_TRANSFER_PLAN.md)
remains a design, not hardware-ready. Server work follows the [access guide](../../docs/server/SMU_SERVER_ACCESS.md).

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
| HI-VQE, paper best (case 1.3) | `−116.604779` | 63,857,547 determinants | External, arXiv:2601.06935v2 Table 3; best published hybrid |
| Phase 0 Arm A singlet | `−116.6053717059` | 7,846,183 determinants | Deployable classical; ⟨S²⟩≈1e−17; replayed; [Phase 0 records](../../results/phase0_20261104/README.md) |

## E. What did we learn?

- Ideal string selection needs 7,000 natural-orbital strings per spin to pass HI-VQE, and canonical orbitals cost 11.5 mEh at that size (6 October truth curve).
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

| Figure | Shows | Built by |
|---|---|---|
| [Error against space size](figures/current/fe2s2_truth_curve.png) | Every route (Arm A, Stage A/B, HI-VQE, BS-SQD) against determinant count (updated 24 Nov 2026) | `scripts/reporting/build_programme_figures.py` |
| [Energy ladder](figures/energy_ladder.png) | Every method against the Phase-B record | `scripts/reporting/generate_2fe_primary_figures.py` |
| [Convergence to the final energy](figures/convergence_to_final_energy.png) | Full-space solvers approaching the record | same |
| [Phase B residual and Rayleigh trajectory](figures/davidson_phase_b_progress.png) | Davidson progress per block | same |
| [Phase B resources by block](figures/davidson_phase_b_block_resources.png) | Wall time and memory | same |
| [DMRG error against discarded weight](figures/dmrg_discarded_weight.png) | Block2 M = 1000–4000 ladder | same |
| [Representation size against energy error](figures/representation_size_vs_error.png) | Selected-CI, DMRG and FCI on one axis | same |
| [Resources against achieved error](figures/resources_vs_error.png) | Cost of each route | same |
| [Sampler closeout and matched controls](figures/sampler_closeout.png) | Historical sampling results | same |
| [Best local quantum-sampled recovery](figures/quantum_best_result.png) | Best sampled recovery, not an accepted quantum result | same |

Use `--only-energy-ladder` with the second script to refresh only the method comparison. The
larger historical plot inventory stays in its original result directories.

## Zero-HQC core-embedding gate — final result

The classical oracle-ceiling study tested whether a frozen 10- or 12-orbital core, expanded with selected environment excitations, could approach the existing 2Fe–2S hybrid reference. The Stage-1 grid is complete (35 points each for core10/core12) and returned **`NO_GO_CORE_SPLIT`**. The best energies are 161.563 and 159.939 mEh above the Phase-B reference; neither passed the HI-VQE threshold. No quantum provider or hardware was used.

Start with the [final report](CORE_ORACLE_PROGRESS.md), which links the plots, all 70 point records, and the machine-readable gate decision. See also the [core-embedding plan](hybrid/HELIOS_CORE_EMBEDDING_PLAN.md) for the gate logic and constraints.
