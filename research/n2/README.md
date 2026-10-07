# N2 dissociation

## A. What is the problem?

This programme follows CAS(14e,28o) N2 from 0.80 A to 3.00 A. Each geometry has its own FCIDUMP and public QAT references. Lower energy is better; values are in Hartree.

## D2h + natural-orbital campaign — 6 October 2026

**All nine geometries now sit 0.6–15.9 µEh below QAT HCI**, each a polished SU(2) DMRG state
replayed in a fresh process to within 4e-13 Eh. The campaign switched to D2h symmetry and
natural orbitals and climbed M = 500 → 4000. 1.50 Å first ended 132.7 µEh above HCI; a rerun
in natural orbitals refined from its own M = 4000 state reached −109.1285628783 Eh at M = 5000
(15.9 µEh below HCI). Energies still fell 5–21 µEh from M = 3000 to 4000, so these are
finite-M upper bounds, not converged limits, and the canonical ledger below is not yet updated.

| R (Å) | 0.80 | 0.90 | 1.00 | 1.10 | 1.20 | 1.50 | 2.00 | 2.50 | 3.00 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Project − HCI (µEh) | −9.0 | −13.0 | −13.4 | −9.6 | −5.7 | −15.9 | −0.6 | −8.3 | −8.9 |

Energies, replay records and logs: [server campaigns, 6–7 October](../../results/server_campaigns_20261006/README.md).
Scripts: `scripts/server/n2_d2h_no_worker.py`, `n2_refine_no.py`, `n2_replay.py`.

## Latest copied-state diagnostic — 6 October 2026

The detached diagnostic has finished and stopped at its predefined convergence gate; M3000 was not launched. Canonical-form equivalence and independent replay passed. The polished M2500 diagnostic energy is −108.9614831044819 Eh, with four-sweep spread 0.104577 µHa versus the unchanged 0.100000 µHa threshold. This remains distinct from the canonical headline below. [Completed review](../../results/reviews/20261006/N2_SERVER_RESULTS_REVIEW.md). New work uses `main`; programme documentation stays in this folder.

## Current results and reference comparisons

Two project checkpoints, **0.90 Å and 3.00 Å**, now reproduce their retained energies in independent replays. **HCI and HI-VQE are external Quantum Advantage Tracker references**; our DMRG results are calculations from this repository, with no QAT acceptance established. Lower energy is better. A finite-method comparison and a matched replay do not certify an exact ground-state energy.

### Where our current results stand

![Current N₂ anchors compared with QAT HCI and HI-VQE references](figures/readme/current_anchors.svg)

At **0.90 Å**, M3000 is **9.777 µHa below HCI** and **76.477 µHa below HI-VQE**. Its fixed-M gate passed, but the M2500→M3000 improvement of 3.501 µHa leaves bond-dimension convergence open. At **3.00 Å**, M2500 is **13.343 µHa above HCI** and **254.157 µHa below HI-VQE**. Its retained-state stability gate **failed**: 0.310 µHa spread versus the unchanged 0.100 µHa threshold.

## Geometry overview

![Full nine-point N₂ reference curve and differences from QAT HCI](figures/readme/full_dissociation_curve.svg)

**QAT contains HCI and HI-VQE reference energies at all nine geometries, from 0.80 to 3.00 Å.** The recent [Yoo et al. paper, arXiv:2601.06935v2](https://arxiv.org/html/2601.06935v2#S3.SS2), revised 12 September 2026, reports this same cc-pVDZ CAS(14e,28o) curve in **Figure 6 and Table 4**. All nine HI-VQE energies match QAT exactly; tight HCI energies match at the paper's six-decimal precision. The plot retains QAT's seven-decimal HCI values. [Transcribed paper data and precision notes](../../benchmarks/reference_results/N2_HIVQE_PAPER_2601_06935V2.json).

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

Detailed sweep, truncation, stability, and resource figures are in the [completed follow-up review](phase2/production/FOLLOWUP_20261005_REVIEW.md). [Plot data and provenance](figures/readme/figure_manifest.json) · [Current status](STATUS.md).

## B. Benchmark definition

The nine instances use `NORB=28`, `NELEC=14`, `Nalpha=Nbeta=7`, and `MS2=0`. Their full FCIDUMP hashes are geometry-indexed in the canonical state file.

## C. Current answer

The production curve is not yet a family-wide certification. The best recorded project values and their statuses are shown in the geometry table above.

## D. What methods did we try?

The programme includes DMRG/MPS production and representation studies, selected-CI pilots, and later planned ML and quantum/hybrid comparisons. Public HCI and HI-VQE values are comparison references, not project results.

## E. What did we learn?

- Public references must be indexed by geometry, not attached only to the 3.00 A endpoint.
- Each geometry requires its own Hamiltonian hash and certification evidence.
- Dissociation changes the representation difficulty and the required bond dimension.

## F. Evidence

- [QAT reference manifest](../../benchmarks/reference_results/N2_QAT_REFERENCE.json)
- [Geometry records](GEOMETRIES.md)
- [Results and claim boundaries](RESULTS.md)
- [Phase 2 protocol](phase2/PHASE2_PROTOCOL.md)
