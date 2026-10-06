# Quantum chemistry benchmark programmes

N2 and 2Fe-2S now share the `main` branch. Each programme has its own research folder, documentation, plots, and evidence links. Shared scientific implementations remain in `chemistry/` and launch/report tools in `scripts/`; historical result paths are preserved for reproducibility.

| Programme | Research folder | Current evidence |
|---|---|---|
| N₂ dissociation, cc-pVDZ CAS(14e,28o) | [research/n2](research/n2/README.md) | Two independently replayed anchors; seven historical records; convergence remains open |
| 2Fe–2S CAS(30e,20o) | [research/2fe2s](research/2fe2s/README.md) | Independently rechecked Phase B Rayleigh state; quantum sampling studies retain negative results |
| 4Fe–4S CAS(54e,36o) | [research/4fe4s](research/4fe4s/README.md) | Separate frontier programme; existing evidence retained |

## N₂

The full published nine-point reference curve spans 0.80–3.00 Å. HCI and HI-VQE are external references; project states have distinct evidence labels.

![Full N2 reference curve and project evidence](research/n2/figures/readme/full_dissociation_curve.svg)

The 5 October copied-state audit passed canonical-form equivalence and independent replay. Four M2500 one-site sweeps at 3.00 Å reached **−108.9614831044819 Eh**, but the unchanged stability and successive-energy gates failed. M3000 was not launched. The canonical headline is preserved separately. At 0.90 Å, M3000's 3.50 µHa improvement over M2500 leaves representation convergence open.

[N2 research and methods](research/n2/README.md) · [Completed diagnostic review](results/reviews/20261006/N2_SERVER_RESULTS_REVIEW.md) · [Server evidence inventory](results/reviews/20261006/N2_SERVER_ARCHIVE_MANIFEST.json)

## 2Fe–2S

The best independently rechecked explicit Phase B Rayleigh state is **−116.60560912042881 Eh**, with residual **9.8649e−8 Eh**. It is a variational upper bound, not a two-sided exact-energy enclosure. The solver stopped on linear dependence before its residual target. Tested quantum proposal routes have not demonstrated an advantage over the documented classical controls.

![2Fe2S classical energy ladder](research/2fe2s/figures/energy_ladder.png)

[2Fe2S research and methods](research/2fe2s/README.md) · [Current status](research/2fe2s/STATUS.md) · [Strategy review and exploratory efficiency studies](docs/STRATEGY_REVIEW_20261005.md)

## Working on the server

Use the [server access guide](docs/server/SMU_SERVER_ACCESS.md), [connection metadata](config/server.env.example), and [agent instructions](AGENTS.md). The common main checkout is documented there; historical programme checkouts and checkpoint paths remain available. Authentication uses the existing SSH configuration. GitHub Actions workflows have been removed; validation commands remain available for manual use.

## Navigation

[Canonical status](results/project_state/CANONICAL_STATUS.json) · [Programme index](research/README.md) · [Reproducibility](REPRODUCIBILITY.md) · [Results index](docs/RESULTS_INDEX.md) · [Shared methods](methods/README.md) · [Scripts](scripts/README.md)

## Canonical headline index

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605609120429 | -116.605425000000 | -0.184120 | CERTIFIED |
| N2 3.00 A | -108.961482857276 | -108.961496200000 | 0.013343 | VALIDATED |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The headline preserves the canonical record; diagnostic results and their failed gates are reported separately above.
