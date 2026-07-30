# N2 thesis-critical status — 2026-07-27

Project interpretation, transfer strategy and breakthrough criteria:
[`GRAND_PROJECT_ROADMAP.md`](../docs/GRAND_PROJECT_ROADMAP.md). Mandatory
submission checks:
[`HELIOS_CHEMISTRY_PREFLIGHT_CHECKLIST.md`](../docs/HELIOS_CHEMISTRY_PREFLIGHT_CHECKLIST.md).

## Current result

The corrected 16-qubit Helios-1E path is validated end to end. The original
Guppy emitter copied Qiskit radians into a half-turn angle type, multiplying
physical rotations by pi and breaking particle-number conservation. The
corrected emitter passes local state-equivalence and sector-leakage checks.

Matched 500-shot Helios-1E results:

| Mode | Actual HQC | Valid sector | Unique/postselected | Recovered | One-iteration error |
|---|---:|---:|---:|---:|---:|
| Ideal | 922.2 | 100.0% | 79 | 79 | 53.815 mHa |
| QSystem noise | 922.2 | 55.2% | 113 | 233 | 9.348 mHa |

The noisy result shows useful determinant-support diversification after
S-CORE. It is not evidence that noise improves the physical state. One noisy
job is insufficient for a thesis claim; replicate it and build a shot-prefix
curve.

## Frozen local decisions

- Recovery: HF initialization, one S-CORE iteration, no cap, recovery seed 0.
- 24q finalist: reps2, 1,508 two-qubit gates.
- 28q finalist: reps3, 2,836 two-qubit gates.
- 24q at 5,000 local shots: 9.104 +/- 0.643 mHa.
- 28q at 10,000 local shots: 10.172 +/- 0.369 mHa.

Helios-1SC estimates:

| Finalist | 500 shots | 2,000 shots | 5,000 shots | 10,000 shots |
|---|---:|---:|---:|---:|
| 24q reps2 | 2,076 | 8,288 | 20,712 | 41,418 HQC |
| 28q reps3 | 3,891 | 15,549 | 38,864 | 77,722 HQC |

These are per-job cost estimates, not cumulative campaign budgets, and do not
establish that the current Helios-1E simulator configuration can execute the
circuits.

## Three-geometry campaign

Geometry-specific 16q and 24q reference packages now exist for R=1.1, 1.5 and
3.0 Angstrom. R=3.0 additionally has a DMRG-natural diagnostic. Orbitals are
not copied across geometries.

The matched 16q synthetic-bit-flip pilot at 2,000 shots gives:

| Geometry/basis | One-iteration error |
|---|---:|
| R=1.1 canonical | 5.639 +/- 1.462 mHa |
| R=1.5 canonical | 0.390 +/- 0.086 mHa |
| R=3.0 canonical | 0.511 +/- 0.098 mHa |
| R=3.0 DMRG-natural | 2.004 +/- 0.107 mHa |

These are reduced-space local proxy results, not Helios or full-basis chemical
accuracy.

## Classical comparator and controller data

The retained SU(2) MPS was coherently expanded to valid Sz determinants. On the
full CAS(14e,28o) Hamiltonian, its nested sampling curve improves monotonically
but remains 125.089 mHa above the independent HCI comparison at 10,000 samples.
This full-56q Cartesian-product result is not directly comparable with the
reduced-28q recovered-joint result.

Controller dataset v2 contains 700 records, 384 admissible rows and 131
leakage-safe groups. It is design-ready but training-ready is false because
only one realistic-noise Helios point exists. No controller has been trained
or selected.

## Required next evidence

1. Replicate the 16q noisy 500-shot job independently, then add matched
   ideal/noisy prefixes at 100, 500 and 2,000 shots.
2. Validate the prepared 24q/28q matrix-product-state emulator smoke
   configuration at 10 shots before any larger execution.
3. Compare quantum and MPS sampling on the same Hamiltonian, determinant-space
   convention, cap and reference.
4. Extend the real Helios campaign to the three geometries with the frozen
   recovery policy.
5. Freeze controller-v3 only after the noisy replication/shot-curve gate; then
   train against the fixed geometry and sample-group splits.

See `results/thesis_critical_audit/AUDIT.md` for the claim boundaries and
`docs/N2_HELIOS_MPS_SMOKE_RUNBOOK.md` for the non-submitting 24q/28q preflight.
