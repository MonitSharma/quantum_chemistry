# N₂ dissociation: CAS(14e,28o) benchmark and geometry continuation

## What is the problem, and why is it important?

The N–N triple bond makes nitrogen a compact, strongly bound molecule near equilibrium. Pulling the atoms apart changes the electronic structure: the bonding electrons become increasingly open-shell and many electronic configurations become important. This makes the dissociation curve a classic test of methods that must describe both weak and strong correlation in one calculation family. Experimental spectroscopy places the equilibrium bond length near 1.098 Å; that physical reference is useful context, while this repository studies a specific finite-basis electronic Hamiltonian. ([NIST Chemistry WebBook](https://webbook.nist.gov/cgi/cbook.cgi?ID=C7727379&Mask=1E9); [Cleland et al., *Taming the First-Row Diatomics*, 2012](https://doi.org/10.1021/ct300504f)).

The benchmark is not one Hamiltonian at one bond length. It is nine geometry-indexed CAS(14e,28o) Hamiltonians spanning 0.80–3.00 Å in the cc-pVDZ basis. Their shared structure creates the central opportunity: track how the wavefunction changes between neighboring geometries and test whether information from one point can reduce the work at the next.

## Key findings at a glance

- **Large, controlled benchmark family:** each geometry has 14 active electrons in 28 spatial orbitals, with `Nalpha=Nbeta=7`. The fixed-`MS=0` determinant space contains `C(28,7)^2 = 1,401,950,721,600` determinants; a direct spin-orbital encoding uses 56 qubits.
- **Strong external references across the full curve:** public QAT HCI and HI-VQE energies are available at all nine geometries. They are geometry-matched comparators, not exact-eigenvalue certificates. The HI-VQE study also describes the all-electron CAS(14e,28o), cc-pVDZ N₂ curve ([Yoo et al., 2026 preprint](https://arxiv.org/abs/2601.06935)).
- **Two independently replayed project anchors:** 0.90 Å M3000 is 9.777 µHa below recorded HCI; 3.00 Å M2500 is 13.343 µHa above it. Seven other geometry records remain historical because their tensors are unavailable.
- **Evidence gates remain visible:** the 0.90 Å fixed-M gate passed; the 3.00 Å retained stability gate failed. A copied-state directional audit and one-site polish are running in a separate detached campaign; M3000 escalation requires new evidence. Neither anchor establishes exact ground-state or bond-dimension convergence.
- **The research question is geometry transfer:** the project is positioned to test whether correlated configurations or compact wavefunction information can be carried along the bond coordinate, with quantum proposals compared against matched classical methods.

## Problem definition

| Property | Value | Notes |
|---|---|---|
| Molecule and state | N₂, ground-state dissociation curve | Bond length `R = 0.80–3.00 Å`; physical state `X ¹Σg⁺` |
| Orbital basis | cc-pVDZ | All-electron benchmark family |
| Active space | CAS(14e,28o) | 14 active electrons; 28 spatial orbitals |
| Spin sector | `Nalpha=Nbeta=7`, `MS=0` | Fixed particle number and spin projection |
| Spin orbitals / direct encoding | 56 | One qubit per spin orbital under a direct encoding |
| Determinant dimension | `C(28,7)^2 = 1,401,950,721,600` | Fixed-`MS=0` determinant sector |
| Hamiltonian identity | Nine geometry-specific FCIDUMPs | SHA-256, geometry, sector, and orbital-order records are in [GEOMETRIES.md](research/n2/GEOMETRIES.md) and the [canonical status file](results/project_state/CANONICAL_STATUS.json) |
| Public comparison data | QAT HCI and HI-VQE | HCI issues [#188–#196](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188); HI-VQE issues [#115–#123](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115) |

## Part I: classical benchmark results

Two project checkpoints, **0.90 Å and 3.00 Å**, now reproduce their retained energies in independent replays. **HCI and HI-VQE are external Quantum Advantage Tracker references**; our DMRG results are calculations from this repository, with no QAT acceptance established. Lower energy is better. A finite-method comparison and a matched replay do not certify an exact ground-state energy.

### Where our current results stand

![Current N₂ anchors compared with QAT HCI and HI-VQE references](research/n2/figures/readme/current_anchors.svg)

At **0.90 Å**, M3000 is **9.777 µHa below HCI** and **76.477 µHa below HI-VQE**. Its fixed-M gate passed, but the M2500→M3000 improvement of 3.501 µHa leaves bond-dimension convergence open. At **3.00 Å**, M2500 is **13.343 µHa above HCI** and **254.157 µHa below HI-VQE**. Its retained-state stability gate **failed**: 0.310 µHa spread versus the unchanged 0.100 µHa threshold.

### The full published N₂ curve

![Full nine-point N₂ reference curve and differences from QAT HCI](research/n2/figures/readme/full_dissociation_curve.svg)

**QAT contains HCI and HI-VQE reference energies at all nine geometries, from 0.80 to 3.00 Å.** The recent [Yoo et al. paper, arXiv:2601.06935v2](https://arxiv.org/html/2601.06935v2#S3.SS2), revised 12 September 2026, reports this same cc-pVDZ CAS(14e,28o) curve in **Figure 6 and Table 4**. All nine HI-VQE energies match QAT exactly; tight HCI energies match at the paper's six-decimal precision. The plot retains QAT's seven-decimal HCI values. [Transcribed paper data and precision notes](benchmarks/reference_results/N2_HIVQE_PAPER_2601_06935V2.json).

The upper panel shows the complete published reference grid; the lower panel resolves differences in microhartree along the same physical bond coordinate. Lines connect reported points, with no fitted or invented energies beyond the published 0.80–3.00 Å range. **Our currently replayed project curve contains only two anchors**, shown as blue diamonds. Open gray circles are seven historical project records whose checkpoint tensor sets are unavailable; they are not newly validated.

<details>
<summary>All nine geometries: energies, source links, and evidence status</summary>

| R (Å) | QAT HCI (Eh) | QAT HI-VQE (Eh) | Project DMRG (Eh) | Δ HCI (µHa) | Project evidence |
|---:|---:|---:|---:|---:|---|
| 0.80 | [-108.6659613](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/196) | [-108.6659061](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/123) | -108.665940835417 | +20.465 | Historical; tensors unavailable |
| 0.90 | [-109.0626004](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/195) | [-109.0625337](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/122) | -109.062610176793 | -9.777 | Replay matched; fixed-M gate passed |
| 1.00 | [-109.2323757](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/194) | [-109.2322559](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/121) | -109.232340309789 | +35.390 | Historical; tensors unavailable |
| 1.10 | [-109.2811222](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/193) | [-109.2810451](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/120) | -109.281075071770 | +47.128 | Historical; tensors unavailable |
| 1.20 | [-109.2685746](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/192) | [-109.2684836](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/119) | -109.268516386610 | +58.213 | Historical; tensors unavailable |
| 1.50 | [-109.1285470](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/191) | [-109.1284202](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/118) | -109.128458816560 | +88.183 | Historical; tensors unavailable |
| 2.00 | [-108.9851887](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/190) | [-108.9849804](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/117) | -108.985119562124 | +69.138 | Historical; tensors unavailable |
| 2.50 | [-108.9641991](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/189) | [-108.9640293](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/116) | -108.964158044484 | +41.056 | Historical; tensors unavailable |
| 3.00 | [-108.9614962](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188) | [-108.9612287](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115) | -108.961482857276 | +13.343 | Replay matched; fixed-M gate **failed** |

`Δ HCI = (E_project − E_HCI) × 10⁶`, in microhartree (µHa). Negative means below the recorded HCI reference. Gaps use the reported, rounded reference energies; they are not uncertainty estimates. Each reference energy links to its geometry-specific QAT submission. Project values come from the canonical ledger; historical entries retain their evidence limitations.

</details>

The historical-versus-live 3.00 Å Hamiltonian equivalence remains unresolved. The comparisons above use the recorded live geometry identity; they do not equate the missing historical integral bytes.

Detailed sweep, truncation, stability, and resource figures are in the [completed follow-up review](research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md). [Plot data and provenance](research/n2/figures/readme/figure_manifest.json) · [Current status](research/n2/STATUS.md).

## Part II: quantum and hybrid research

The N₂ quantum question should use the structure of the full trajectory. Instead of asking whether a quantum circuit can independently solve the 3.00 Å endpoint, ask whether a quantum-generated proposal can identify useful configurations that appear as the bond changes.

### Geometry-transferred selected CI

At a geometry `Rᵢ`, construct and validate a determinant support. Align orbitals between `Rᵢ` and `Rᵢ₊₁`, transfer the previous support or wavefunction parameters, then compare quantum and classical methods for proposing the newly important configurations. The target comparison holds the selected-CI diagonalizer, recovery procedure, Hamiltonian, and proposal budget fixed.

Useful matched controls include heat-bath/residual selection, residual plus two-hop expansion, random configurations passed through the same recovery, and classical simulation of the same circuit ansatz. Report energy error versus determinant count and shots, the number of useful new configurations, and transfer efficiency. This controls for the possibility that classical recovery—not the quantum proposer—accounts for an apparent gain, a concern highlighted in recent QSCI recovery analysis ([Vaquero-Sabater et al., 2026 preprint](https://arxiv.org/abs/2605.23697)).

### Reduced-width and trial-wavefunction routes

Half-qubit SQD and QSCI-assisted ph-AFQMC are relevant candidate methods, but published demonstrations with smaller N₂ active spaces are methodological context rather than direct numerical comparisons for this CAS(14e,28o) benchmark ([HSQD, 2026 preprint](https://arxiv.org/abs/2602.01165); [SQD + ph-AFQMC, 2025](https://doi.org/10.1021/acs.jctc.5c01407)). If pursued, a quantum-derived selected space could also be tested as an AFQMC trial state and compared at equal classical trial complexity against HCI and compressed-DMRG trials.

No N₂ quantum or hybrid energy is currently promoted as a project result. HI-VQE entries in the ledger are external comparison data. The N₂ quantum lane is for planning and provenance; method choices should follow the classical replay and matched-control gates, not precede them.

## Strategic path forward

1. **Resolve the remaining classical evidence gates.** Diagnose the 3.00 Å directional difference on copied checkpoints, preserve the failed retained gate, and assess the remaining 0.90 Å bond-dimension change. Recover missing historical tensors before promoting a complete curve.
2. **Build a classical representation map.** Track bond dimension, discarded weight, orbital overlaps/order, natural occupations, entanglement, and determinant support across representative compressed, equilibrium, intermediate, and stretched geometries.
3. **Establish geometry continuation classically.** Verify orbital matching and support transfer between neighboring geometries, with a fresh-geometry baseline and equal-budget classical controls.
4. **Evaluate quantum proposals only after the controls are ready.** Compare the proposal mechanism alone, and retain negative outcomes if the matched classical method is as good or better.

The research focus is therefore **representation change and useful information transfer along the N₂ bond coordinate**. The project seeks an accurate, replayable potential-energy curve first; quantum utility is a separate, controlled question. No experiments were started for this README revision.

## N₂ research map and evidence

- [Detailed N₂ overview](research/n2/README.md)
- [Current status and certification blocker](research/n2/STATUS.md)
- [Numerical results and claim boundaries](research/n2/RESULTS.md)
- [Geometry-specific FCIDUMP hashes](research/n2/GEOMETRIES.md)
- [Methods and reproduction guide](research/n2/METHODS.md), [reproduce results](research/n2/REPRODUCE.md)
- [Phase 2 protocol](research/n2/phase2/PHASE2_PROTOCOL.md) and [execution audit](research/n2/phase2/EXECUTION_AUDIT.md)
- [Canonical system state](results/project_state/CANONICAL_STATUS.json)
- [Public QAT reference manifest](benchmarks/reference_results/N2_QAT_REFERENCE.json)
- [Readme comparison plot generator](scripts/reporting/build_n2_readme_comparisons.py)

## Other benchmark systems

This repository also tracks 2Fe–2S and 4Fe–4S. The generated headline summary is preserved below; detailed reports and scientific claim boundaries live in each system’s research directory.

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.961482857276 | -108.961496200000 | 0.013343 | VALIDATED |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The table above is generated from [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). It is a compact project index; for N₂ curve claims use the replayed, geometry-indexed ledger above.

For implementation entry points, see [`chemistry/`](chemistry/), [`methods/`](methods/), [`scripts/`](scripts/), and [`tests/`](tests/). Repository-wide reproduction guidance is in [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md); historical context is under [`docs/archive/`](docs/archive/).

## Current canonical records — 5 October 2026

The N₂ headline row reports the independently replayed 3.00 Å M2500 state. Its retained stability gate failed, and no exact-ground-state certificate is claimed. The current 0.90 Å M3000 anchor is presented separately above.

Programme pages: [N2](research/n2/), [2Fe–2S](research/2fe2s/), [4Fe–4S](research/4fe4s/).

The copied-state diagnostic is running under nohup on the server. [Frozen plan, launch receipt, validation, and inspection commands](results/n2_phase2/production/directional_20261005/README.md). This documentation revision starts no additional calculation.
