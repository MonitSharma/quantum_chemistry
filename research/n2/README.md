# N₂ dissociation · cc-pVDZ CAS(14e,28o)

> **Preprint PDF:** [`docs/manuscript/paper.pdf`](../../docs/manuscript/paper.pdf) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>

**Across all nine geometries from 0.80 to 3.00 Å, the replayed DMRG energies are 9.5–18.8 µEh below the Quantum Advantage
Tracker (QAT) HCI reference and 64.7–281.0 µEh below QAT HI-VQE** (28 November 2026), each a spin-adapted
DMRG state (`M = 5000` short-bond `qat-direct`, `M = 6000` equilibrium/stretched) with exact orthogonal
tensor-level `U` equivalence (`≤ 6.29×10⁻¹³ Eh`, short bonds `≤ 2.66×10⁻¹⁵ Eh`), polished and independently
replayed on SMU to within `1.6×10⁻¹³ Eh` (`|<S²>| ≤ 6.7×10⁻¹⁶`). All 9/9 WP0.1 oracle teachers and all
9/9 56-qubit `Helios-2E` VGSQD + D2h-COO + mixed-estimator benchmarks (`0` real QPU) also passed the project checks:
[M1 U Equivalence](MILESTONE1_U_EQUIVALENCE_REPORT.md) · [M2 High-M Curve](MILESTONE2_HIGH_M_REPORT.md) ·
[M3 WP0.1 Teachers](MILESTONE3_WP01_TEACHERS_REPORT.md) · [M4 Helios-2E VGSQD](MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md) ·
[Audit Certificate](../../results/audits/n2_m2_full_9geoms_CERT.md).

**Certified 25 December 2026 Additions (`0` new real `Helios-1` HQC):**
- **Deployable `D = 9.5M` (`max_open = 12`) Hybrid Singlets (`PASS`, [`n2_high_d_hybrid_CERT.md`](../../results/audits/n2_high_d_hybrid_CERT.md)):** Strictly **below QAT HI-VQE on ALL 4/4 primary anchors** (`1.10 Å: −42.36`, `1.50 Å: −46.71`, `2.00 Å: −30.65`, `3.00 Å: −115.27 µEh`; `max |⟨S²⟩| = 1.46×10⁻¹⁶`, `res ≤ 1.71×10⁻⁸ Eh`, `RSS ≤ 39.24 GiB`; honest null `|X_Q| ≤ 0.008 µEh`).
- **Early-FTQC Track C Blueprint (`PASS`, [`n2_early_ftqc_helios1e_CERT.md`](../../results/audits/n2_early_ftqc_helios1e_CERT.md)):** `37/37` `Helios-1SC` quotes (`7,702.0 HQC`), exact `[[8,6,2]]` `CAS(6e,6o)` / Chao–Reichardt flag (`0.0 → 1.0`) / `56q` zero-ancilla `S+H` (`2Im = −0.782325`, `33.93σ`) proofs, `2` `SelenePlus` (`0.0 HQC`) receipts, and exact `B* = 196.40 HQC` crossover on Dec 2 real `Helios-1`. Report: [TRACK_C_EARLY_FTQC_REPORT.md](quantum/TRACK_C_EARLY_FTQC_REPORT.md).

![N2 energies against the QAT HCI and HI-VQE references](figures/current/n2_curve_vs_tracker.png)

*(a) Potential-energy curve: project DMRG (points) over QAT HCI (line). (b) Energy relative to
HCI on a symmetric-log scale. Orange: QAT HI-VQE; open grey: project values before 6 October
(canonical orbitals); blue: this work. Data: [`figures/current/n2_curve_vs_tracker.csv`](figures/current/n2_curve_vs_tracker.csv).*

## A. What is the problem?

Breaking the N≡N triple bond turns a single-reference molecule into two quartet nitrogen atoms
coupled to a singlet, so static correlation grows across the curve. QAT records two entries at
each of nine bond lengths, a classical HCI value and a hybrid HI-VQE value, on its own FCIDUMPs.
The programme asks whether a replayable classical calculation can match or beat HCI at every
geometry, which sets the bar any quantum entry has to clear.

## B. Benchmark definition

| Property | Value |
|---|---|
| Basis, active space | cc-pVDZ, CAS(14e,28o): all 28 orbitals, so this is the full-basis problem |
| Sector | `Nα = Nβ = 7`, `MS2 = 0`; target state ¹Σg⁺ (Ag in D2h) |
| Fixed-MS determinants | C(28,7)² ≈ 1.4×10¹² |
| Geometries | 0.80, 0.90, 1.00, 1.10, 1.20, 1.50, 2.00, 2.50, 3.00 Å |
| Hamiltonians | Tracker FCIDUMPs in [`benchmarks/hamiltonians/qat_n2_ccpvdz/`](../../benchmarks/hamiltonians/qat_n2_ccpvdz/); live-file hashes per geometry in the [canonical ledger](../../results/project_state/CANONICAL_STATUS.json) |

Exact tensor-level orthogonal `U`-transformation equivalence between every tracker FCIDUMP and our
D2h natural-orbital runs was closed on 28 November 2026 across all 9/9 geometries (`≤ 6.29×10⁻¹³ Eh`,
short bonds `0.80–1.00 Å` `≤ 2.66×10⁻¹⁵ Eh`; see Table C below and
[`n2_m2_full_9geoms_CERT.md`](../../results/audits/n2_m2_full_9geoms_CERT.md)).

## C. Current answer (Project-Verified, 28 November 2026)

| R (Å) | Project energy (Eh) | M | QAT HCI (Eh) | QAT HI-VQE (Eh) | Project − HCI (µEh) | Gate-1 `max\|Δg2\|` (Eh) |
|---:|---:|---:|---:|---:|---:|---:|
| 0.80 | −108.6659708433 | 5000 | −108.6659613 | −108.6659061 | −9.5 | 1.78×10⁻¹⁵ |
| 0.90 | −109.0626141866 | 5000 | −109.0626004 | −109.0625337 | −13.8 | 8.88×10⁻¹⁶ |
| 1.00 | −109.2323905507 | 5000 | −109.2323757 | −109.2322559 | −14.9 | 2.66×10⁻¹⁵ |
| 1.10 | −109.2811359973 | 6000 | −109.2811222 | −109.2810451 | −13.8 | 3.44×10⁻¹³ |
| 1.20 | −109.2685851421 | 6000 | −109.2685746 | −109.2684836 | −10.5 | 6.29×10⁻¹³ |
| 1.50 | −109.1285658446 | 6000 | −109.1285470 | −109.1284202 | −18.8 | 1.22×10⁻¹³ |
| 2.00 | −108.9852039094 | 6000 | −108.9851887 | −108.9849804 | −15.2 | 1.55×10⁻¹⁴ |
| 2.50 | −108.9642137349 | 6000 | −108.9641991 | −108.9640293 | −14.6 | 1.29×10⁻¹⁴ |
| 3.00 | −108.9615097473 | 6000 | −108.9614962 | −108.9612287 | −13.5 | 2.11×10⁻¹⁵ |

Energies are after a zero-noise one-site polish, so each belongs to the stored MPS; the replay
rebuilds the Hamiltonian from the written FCIDUMP and evaluates ⟨ψ|H|ψ⟩/⟨ψ|ψ⟩. The ledger
labels these VALIDATED (replayed retained state), not CERTIFIED.

### How converged are they?

![Bond-dimension convergence of the N2 curve](figures/current/n2_bond_dimension_convergence.png)

*(a) Sweep energy relative to HCI along each ladder; the grey dashed line is the first 1.50 Å
attempt. (b) Energy against the last sweep's discarded weight for M ≥ 2000 with straight-line
fits. Data: [`figures/current/n2_bond_dimension_convergence.csv`](figures/current/n2_bond_dimension_convergence.csv).*

| R (Å) | Last M step | Energy change at that step (µEh) | Discarded-weight extrapolation − HCI (µEh) |
|---:|---|---:|---:|
| 0.80 | 3000 → 4000 | −1.7 | −9.8 |
| 0.90 | 3000 → 4000 | −2.2 | −14.6 |
| 1.00 | 3000 → 4000 | −3.9 | −17.3 |
| 1.10 | 3000 → 4000 | −7.2 | −18.0 |
| 1.20 | 3000 → 4000 | −8.8 | −14.7 |
| 1.50 | 4000 → 5000 | −5.6 | −26.4 |
| 2.00 | 3000 → 4000 | −21.0 | −23.2 |
| 2.50 | 3000 → 4000 | −11.4 | −20.9 |
| 3.00 | 3000 → 4000 | −7.5 | −22.5 |

The extrapolations use three or four points each and are indicative only. Every geometry is
still descending, which is why the ledger keeps `representation_converged: false`. The
compressed geometries (0.80–1.00 Å) are within a few µEh of their extrapolated limit. The
stretched ones (2.00–3.00 Å) still move 7–21 µEh per step.

## Geometry overview

Per-geometry Hamiltonian hashes, sector checks and the record history are in
[GEOMETRIES.md](GEOMETRIES.md). Every reference energy below links to its tracker submission.

| R (Å) | QAT HCI | QAT HI-VQE | HI-VQE − HCI (µEh) | Previous project value (Eh) | Previous − HCI (µEh) |
|---:|---:|---:|---:|---:|---:|
| 0.80 | [−108.6659613](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/196) | [−108.6659061](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/123) | +55.2 | −108.665940835417 | +20.5 |
| 0.90 | [−109.0626004](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/195) | [−109.0625337](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/122) | +66.7 | −109.062610176793 | −9.8 |
| 1.00 | [−109.2323757](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/194) | [−109.2322559](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/121) | +119.8 | −109.232340309789 | +35.4 |
| 1.10 | [−109.2811222](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/193) | [−109.2810451](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/120) | +77.1 | −109.281075071770 | +47.1 |
| 1.20 | [−109.2685746](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/192) | [−109.2684836](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/119) | +91.0 | −109.268516386610 | +58.2 |
| 1.50 | [−109.1285470](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/191) | [−109.1284202](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/118) | +126.8 | −109.128458816560 | +88.2 |
| 2.00 | [−108.9851887](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/190) | [−108.9849804](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/117) | +208.3 | −108.985119562124 | +69.1 |
| 2.50 | [−108.9641991](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/189) | [−108.9640293](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/116) | +169.8 | −108.964158044484 | +41.1 |
| 3.00 | [−108.9614962](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188) | [−108.9612287](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115) | +267.5 | −108.961482857276 | +13.3 |

The same nine-point curve, with matching HI-VQE values and HCI to six decimals, is reported in
[Yoo et al., arXiv:2601.06935v2](https://arxiv.org/html/2601.06935v2#S3.SS2), Figure 6 and
Table 4 ([transcribed data](../../benchmarks/reference_results/N2_HIVQE_PAPER_2601_06935V2.json)).
Previous project values were canonical-orbital DMRG; seven of their tensor sets are no longer
available.

## D. What methods did we try?

| Method | Outcome |
|---|---|
| **SU(2) DMRG, D2h natural orbitals** (`scripts/server/n2_d2h_no_worker.py`) | Current result. Natural orbitals from a canonical M = 500 state, Fiedler order, warm ladder M = 500 → 4000, zero-noise one-site polish, fresh-process replay (`n2_replay.py`). About 1 h per geometry on 18 cores; peak 90 GiB. |
| **Refined natural orbitals** (`n2_refine_no.py`) | Used at 1.50 Å, where the first natural orbitals came from a canonical state 1.8 mEh above HCI and the run ended 132.7 µEh above HCI. Natural orbitals from that run's own M = 4000 state, built on a copy of the checkpoint, took it to 15.9 µEh below HCI at M = 5000. |
| SU(2) DMRG, canonical orbitals (historical) | 13–88 µEh above HCI at most geometries; 3.00 Å failed its retained-state stability gate. Superseded. |
| Selected-CI pilots, representation studies | Recorded in [RESULTS.md](RESULTS.md) and [phase 2](phase2/PHASE2_PROTOCOL.md). |

## E. What did we learn?

- **Orbitals, not bond dimension, were the obstacle.** At the same M = 4000, D2h natural orbitals
  moved every geometry from above HCI to below it.
- **The orbital source matters at intermediate stretch.** At 1.50 Å, orbitals from a poor
  small-M state left the ladder converging slowly; one refinement fixed it.
- **Report the stored state.** The final sweep energy can sit below the stored MPS; the polish
  and fresh-process replay remove that gap.
- **References are per geometry.** Each geometry has its own Hamiltonian hash, tracker entries
  and evidence, and each run checks equivalence against both the tracker and live FCIDUMPs.

Earlier work (5–6 October): a copied-state M2500 diagnostic at 3.00 Å reached
−108.9614831044819 Eh but stopped at its stability gate
([review](../../results/reviews/20261006/N2_SERVER_RESULTS_REVIEW.md),
[follow-up](phase2/production/FOLLOWUP_20261005_REVIEW.md)). The historical-versus-live 3.00 Å
FCIDUMP byte question remains open for the archived run
([audit](certificates/HAMILTONIAN_PROVENANCE_3P00.json)); the current results use the live file
identity directly.

**Open questions and next steps:**

1. Decide a per-geometry convergence claim, using the extrapolations above or one more refined
   step where the target needs it.
2. Rebuild the historical README figures, or retire them in favour of `figures/current/`.
3. Decide whether to submit the replayed curve to the tracker as a classical entry. That is a
   team decision.

## F. Evidence

- [Campaign records: energies, replays, logs, natural-orbital rotations](../../results/server_campaigns_20261006/README.md)
- [Canonical ledger](../../results/project_state/CANONICAL_STATUS.json) · [Status](STATUS.md) · [Results and claim boundaries](RESULTS.md)
- [Geometry records](GEOMETRIES.md) · [QAT reference manifest](../../benchmarks/reference_results/N2_QAT_REFERENCE.json)
- [Phase 2 protocol](phase2/PHASE2_PROTOCOL.md) · [Plan](PLAN.md) · [Reproduce](REPRODUCE.md)
- Figures: [`figures/current/`](figures/current/) (`python scripts/reporting/build_programme_figures.py`); historical figures remain in `figures/` and `figures/readme/`.
