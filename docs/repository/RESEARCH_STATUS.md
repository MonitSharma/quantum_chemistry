# Canonical research status

## Current branch model

The long-lived branches are `main`, `development`, and `autosqd`. Historical
phase branches are represented by immutable tags. `development` contains the
cumulative B6→B9→weekend research line plus the stable `main` history; `main`
remains stable and was not changed; `autosqd` remains isolated.

## Completed phases

- **B6:** server recovery infrastructure and G128 recovery line.
- **B7:** matched controls, C4 ASCI/CIPSI, C5 Dice attribution, and final
  `CLOSED_NOT_SUPPORTED` result.
- **B8/B9:** lineage, mechanism, productivity analysis, and a preregistered
  0 mHa improvement stop.
- **Weekend:** QAT input audit, bounded TrimCI Phase-0 and orbital-optimization
  pilots, N2/2Fe2S/4Fe4S controls, DMRG smoke, literature audit, and RA-BSQD
  design. Quantum resource use remains zero.

## Best current exploratory results

| System | Best result | Status |
|---|---|---|
| 2Fe2S | -116.57910389491774 Eh, best recorded residual extension | OrbOpt strict replay PASS; bounded determinant-level rerun PASS |
| N2 3.00 Å | -108.9187268911662 Eh, 10,512 determinants | TrimCI K10; K50 aborted by invalid non-nested gate |
| 4Fe4S | -327.0427023211641 Eh, K10 selected determinants | strict compact control PASS; residual scaling PASS |

The weekend energies are **upstream-reported variational energies**. They are
not independently replayed project-side Rayleigh energies. The runner did not
persist explicit determinant/coefficient wavefunctions; this is a known
artifact limitation.

The supplied bounded TrimCI reproduction missed by approximately 404.6 mHa:
`REPRODUCTION_FAILED / NOT VALIDATED_AGAINST_SUPPLIED_REFERENCE`. Weekend
artifacts called COO K10k/K50k are bounded TrimCI Phase-0 plus orbital
optimization pilots, not full three-phase COO reproductions.

## Frozen negative results

B7 is `CLOSED_NOT_SUPPORTED`. B9 stopped at 0 mHa improvement and did not
authorize K25/K50. The N2 K50 observation is retained, but its interpretation
is `ABORTED_BY_INVALID_NON_NESTED_GATE`: independently generated K10 and K50
spaces need not be nested, so a monotonicity failure is not a scientific
failure claim.

## Phase2 status

The residual-phase2 campaign has reproduced and strictly certified the stronger
2Fe2S Phase-0 + OrbOpt state. Compact 2Fe and 4Fe cores, completed prospective
residual scaling, coherence, first-order, coherent-Krylov, and QSCI-CMP offline
artifacts are preserved under `results/residual_phase2/`. The historical deep
2Fe scaling output is aggregate-only and does not contain determinant-level
selected-space replay data; that limitation is recorded in the final report.
A bounded rerun at K=50/100/250 now persists determinant-level
selection/coefficient artifacts and independently replays PASS for all 36 cases.

N2 status is `NUMERICAL_CERTIFICATION_PASS`, with
`SCIENTIFIC_ACCURACY_AT_3A_INSUFFICIENT` and `FULL_CURVE_HOLD`. The strict
numerical certificate must not be presented as an accurate dissociation result.

## Technical debt

- Full TrimCI/COO reproduction and independent Rayleigh replay.
- Broader persisted determinant/coefficient wavefunction coverage for the deep
  2Fe scaling cores.
- N2 K50 redo only under valid nested-space semantics.
- AFQMC remains deferred because the frozen HPC environment lacks the required
  production package; no production run is claimed.
- The coherent-Krylov circuit is an offline ideal simulation only; no provider,
  emulator HQC, or physical QPU call is authorized.

## Quantum status

**HOLD.** Provider calls, emulator HQCs, and physical QPU calls are all zero.

## Next scientific program

Preserve determinant-level selection/checkpoint artifacts in any future scaling
runner revision. Keep provider preflight on HOLD/NO_GO unless the preregistered
offline promotion gate passes.
