# N₂ dissociation: CAS(14e,28o) benchmark and geometry continuation

## What is the problem, and why is it important?

The N–N triple bond makes nitrogen a compact, strongly bound molecule near equilibrium. Pulling the atoms apart changes the electronic structure: the bonding electrons become increasingly open-shell and many electronic configurations become important. This makes the dissociation curve a classic test of methods that must describe both weak and strong correlation in one calculation family. Experimental spectroscopy places the equilibrium bond length near 1.098 Å; that physical reference is useful context, while this repository studies a specific finite-basis electronic Hamiltonian. ([NIST Chemistry WebBook](https://webbook.nist.gov/cgi/cbook.cgi?ID=C7727379&Mask=1E9); [Cleland et al., *Taming the First-Row Diatomics*, 2012](https://doi.org/10.1021/ct300504f)).

The benchmark is not one Hamiltonian at one bond length. It is nine geometry-indexed CAS(14e,28o) Hamiltonians spanning 0.80–3.00 Å in the cc-pVDZ basis. Their shared structure creates the central opportunity: track how the wavefunction changes between neighboring geometries and test whether information from one point can reduce the work at the next.

## Key findings at a glance

- **Large, controlled benchmark family:** each geometry has 14 active electrons in 28 spatial orbitals, with `Nalpha=Nbeta=7`. The fixed-`MS=0` determinant space contains `C(28,7)^2 = 1,401,950,721,600` determinants; a direct spin-orbital encoding uses 56 qubits.
- **Strong external references across the full curve:** public QAT HCI and HI-VQE energies are available at all nine geometries. They are geometry-matched comparators, not exact-eigenvalue certificates. The HI-VQE study also describes the all-electron CAS(14e,28o), cc-pVDZ N₂ curve ([Yoo et al., 2026 preprint](https://arxiv.org/abs/2601.06935)).
- **A promising but still exploratory MPS curve:** retained-checkpoint replay energies sit 0.0009–0.0882 mHa above the corresponding HCI entries, with an HCI-relative error spread of about 0.0873 mHa. This is a diagnostic result, not a certified project reference.
- **Fresh anchor replay now passes:** the September 29 corrective campaign retained reproducible states at 0.90 Å and 3.00 Å. Their direct energies are 0.922 and 48.696 microhartree above the recorded HCI comparators. The former optimized successfully; the latter remains unconverged after one continuation. Neither establishes bond-dimension convergence. Historical nine-point tensors are absent, so the older full curve remains exploratory.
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

The table and figures below use the independently replayed retained-MPS energies, rather than the optimizer’s original “latest energy” entries. Each replay evaluates a saved state against its geometry’s Hamiltonian. The replay calculations pass the Hamiltonian, sector, and ordering checks; however, each replay energy differs from its source energy by more than the required tolerance. The MPS values therefore remain **exploratory**.

### N₂ energy curve

The potential-energy view makes the shared chemical trajectory visible. The method differences are small on the full-curve scale, so the error view below resolves them in milli-Hartree.

![N₂ CAS(14e,28o) dissociation curve comparing QAT HCI, HI-VQE, and retained-checkpoint MPS replay](research/n2/figures/readme_n2_curve.svg)

![Energy differences along the N₂ bond coordinate relative to geometry-matched HCI](research/n2/figures/readme_n2_errors.svg)

### Geometry-indexed results ledger

Energies are in Hartree. `Δ HCI` is the retained-checkpoint replay energy minus the QAT HCI energy, in mHa. Lower energy is better. The reference values and per-geometry Hamiltonian hashes are documented in [N₂ results](research/n2/RESULTS.md) and [geometry records](research/n2/GEOMETRIES.md).

| R (Å) | QAT HCI (Eh) | QAT HI-VQE (Eh) | Retained MPS replay (Eh) | Δ HCI (mHa) | Project status |
|---:|---:|---:|---:|---:|---|
| 0.80 | -108.6659613 | -108.6659061 | -108.6659408354 | +0.0205 | Exploratory; replay gate fails |
| 0.90 | -109.0626004 | -109.0625337 | -109.0625994822 | +0.0009 | Exploratory; replay gate fails |
| 1.00 | -109.2323757 | -109.2322559 | -109.2323403098 | +0.0354 | Exploratory; replay gate fails |
| 1.10 | -109.2811222 | -109.2810451 | -109.2810750718 | +0.0471 | Exploratory; replay gate fails |
| 1.20 | -109.2685746 | -109.2684836 | -109.2685163866 | +0.0582 | Exploratory; replay gate fails |
| 1.50 | -109.1285470 | -109.1284202 | -109.1284588166 | +0.0882 | Exploratory; replay gate fails |
| 2.00 | -108.9851887 | -108.9849804 | -108.9851195621 | +0.0691 | Exploratory; replay gate fails |
| 2.50 | -108.9641991 | -108.9640293 | -108.9641580445 | +0.0411 | Exploratory; replay gate fails |
| 3.00 | -108.9614962 | -108.9612287 | -108.9614475463 | +0.0487 | Exploratory; replay gate fails |

The observed HCI-relative replay errors span 0.0009–0.0882 mHa. Their nonparallelity error (NPE), defined as `max_R(ΔE) − min_R(ΔE)`, is approximately 0.0873 mHa. HCI is an accepted project comparator, not a rigorous exact-FCI bound, and the replay mismatch prevents promotion of the MPS curve as a certified result.

### What the classical evidence says

1. **Fix persistence before extending the energy claim.** A production value is useful only when the retained checkpoint reproduces it in a fresh evaluation. The discrepancy affects every geometry, so it is the first evidence-chain repair. The current status proposes targeted attention to 0.90 and 3.00 Å before any curve-wide promotion.
2. **Separate a low energy error from a certified result.** At 0.90 Å the replay lies about 0.0009 mHa above HCI; the original production log was nominally lower, but that lower value did not replay from the retained checkpoint. It is not a claim that the project beat HCI.
3. **Keep each Hamiltonian distinct.** Geometry-specific FCIDUMP hashes are part of the benchmark identity. In particular, the historical-versus-live 3.00 Å Hamiltonian equivalence is still unresolved, so values from different hashes must not be combined.
4. **Measure representation difficulty along R.** The important classical baseline is not only energy at the endpoint; it is how bond dimension, discarded weight, determinant support, and orbital alignment change as the bond breaks.

## Part II: quantum and hybrid research

The N₂ quantum question should use the structure of the full trajectory. Instead of asking whether a quantum circuit can independently solve the 3.00 Å endpoint, ask whether a quantum-generated proposal can identify useful configurations that appear as the bond changes.

### Geometry-transferred selected CI

At a geometry `Rᵢ`, construct and validate a determinant support. Align orbitals between `Rᵢ` and `Rᵢ₊₁`, transfer the previous support or wavefunction parameters, then compare quantum and classical methods for proposing the newly important configurations. The target comparison holds the selected-CI diagonalizer, recovery procedure, Hamiltonian, and proposal budget fixed.

Useful matched controls include heat-bath/residual selection, residual plus two-hop expansion, random configurations passed through the same recovery, and classical simulation of the same circuit ansatz. Report energy error versus determinant count and shots, the number of useful new configurations, and transfer efficiency. This controls for the possibility that classical recovery—not the quantum proposer—accounts for an apparent gain, a concern highlighted in recent QSCI recovery analysis ([Vaquero-Sabater et al., 2026 preprint](https://arxiv.org/abs/2605.23697)).

### Reduced-width and trial-wavefunction routes

Half-qubit SQD and QSCI-assisted ph-AFQMC are relevant candidate methods, but published demonstrations with smaller N₂ active spaces are methodological context rather than direct numerical comparisons for this CAS(14e,28o) benchmark ([HSQD, 2026 preprint](https://arxiv.org/abs/2602.01165); [SQD + ph-AFQMC, 2025](https://doi.org/10.1021/acs.jctc.5c01407)). If pursued, a quantum-derived selected space could also be tested as an AFQMC trial state and compared at equal classical trial complexity against HCI and compressed-DMRG trials.

No N₂ quantum or hybrid energy is currently promoted as a project result. HI-VQE entries in the ledger are external comparison data. The N₂ quantum lane is for planning and provenance; method choices should follow the classical replay and matched-control gates, not precede them.

## Strategic path forward

1. **Repair the retained-MPS evidence chain.** Match FCIDUMP hash, geometry, sector, orbital ordering, source energy, saved checkpoint, and independent replay. Begin with the proposed 0.90 and 3.00 Å anchors.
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
- [Readme plot generator](scripts/reporting/build_n2_readme_figures.py)

## Other benchmark systems

This repository also tracks 2Fe–2S and 4Fe–4S. The generated headline summary is preserved below; detailed reports and scientific claim boundaries live in each system’s research directory.

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.961447504370 | -108.961496200000 | 0.048696 | VALIDATED |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The table above is generated from [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json). It is a compact project index; for N₂ curve claims use the replayed, geometry-indexed ledger above.

For implementation entry points, see [`chemistry/`](chemistry/), [`methods/`](methods/), [`scripts/`](scripts/), and [`tests/`](tests/). Repository-wide reproduction guidance is in [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md); historical context is under [`docs/archive/`](docs/archive/).

## Current canonical records — 1 October 2026



The N2 row reports the fresh replay-verified 3.00 Å retained state, with unconverged optimization; the historical curve above remains separate. These records do not establish exact ground-state energies.

Programme pages: [N2](research/n2/), [2Fe–2S](research/2fe2s/), [4Fe–4S](research/4fe4s/).

Overnight preparation is in `scripts/runners/n2_anchor_refinement.py` and `results/n2_phase2/production/refinement_20261001/PLAN.json`. Production is not launched by preparation.
