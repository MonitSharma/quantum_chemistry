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
| 2Fe2S | -116.52766829291882 Eh, 53,158 determinants | bounded Phase-0 + OrbOpt pilot; HOLD |
| N2 3.00 Å | -108.9187268911662 Eh, 10,512 determinants | TrimCI K10; K50 aborted by invalid non-nested gate |
| 4Fe4S | -326.78602425014503 Eh, 53,158 determinants | bounded Phase-0 + OrbOpt pilot; HOLD |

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

## Technical debt

- Full TrimCI/COO reproduction and independent Rayleigh replay.
- Persisted determinant/coefficient wavefunction artifacts.
- N2 K50 redo only under valid nested-space semantics.
- AFQMC diagnostic and ML pilot have not run.
- No real quantum circuit has been built; HQC cost is unpriced.

## Quantum status

**HOLD.** Provider calls, emulator HQCs, and physical QPU calls are all zero.

## Next scientific program

Perform a properly specified full TrimCI/COO reproduction and validation before
any quantum preparation or new campaign.
