# BUDGET-SQD SCI QAT Phase B.3 Production Protocol

Status: `FROZEN_LOCAL_ONLY_2026-08-12`

## Scope and execution boundary

This phase is local-only. Absolute physical execution is forbidden: no H2,
H2-2, Helios, IBM, or QPU submission is permitted. New emulator execution is
also frozen at zero. Historical emulator arrays may be reanalyzed only as a
separate stratum. The B3 namespace must record physical execute count `0` and
new emulator job count `0`.

The current branch remains `main` at the preserved B2 baseline. Historical B1,
B-R, and B2 reports, validators, and conclusions are immutable inputs. The B2
recommendation `STOP_QAT_BUDGET_SQD_SCI` remains frozen, but does not prevent
this diagnostic B3 implementation audit.

## Solver definition

The production solver is true iterative explicit-joint selected CI over
`(alpha_bits, beta_bits)` determinants in the common `(15,15)` electron sector
and 20 spatial orbitals. Each iteration must:

1. diagonalize the current selected space with a sparse/matrix-free
   Hamiltonian action;
2. enumerate connected alpha and beta singles, same-spin doubles, and mixed
   alpha/beta doubles;
3. accumulate coefficient-dependent external scores; and
4. add a deterministic selected batch without Cartesian alpha/beta padding.

The implementation must not perform a production `K²` determinant-pair scan.
It records raw connected candidates, unique external candidates, scored and
passing candidates, selected batch size, sparse structural edges, residual,
wall time, and the score method. Static ASCI prefixes are diagnostics only.

Required score modes are `HCI_THRESHOLD`, `HCI_TOP_B`, `EN_TOP_B`, and
`ASCI_STYLE_TOP_B`. Candidate scores are evaluated from the current
coefficients and current variational energy; denominators are protected and
reported. The final reported energy is variational in the final selected
space, with residual norm recorded.

## Frozen benchmark settings

The feasible local production benchmark is frozen before primary seed
comparison as `max_determinants=250`, `batch_size=50`,
`coefficient_core=None` (all selected determinants contribute external
scores), and `max_iterations=8`. The extended EN check uses
`max_determinants=500`, `batch_size=50`, `coefficient_core=None`, and
`max_iterations=10`. These settings are not tuned per seed or after inspecting
the seed outcomes. A coefficient-core truncation is retained only as a
separate exploratory performance control and is never substituted for the
primary all-selected path.

The primary comparison uses the five historical physical job IDs
`H2_v2_25`, `H2_v2_50`, `H2_v3_confirm_01`, `H2_v3_confirm_02`, and
`H2_v3_confirm_03`. At `r=5`, every seed is `HF` plus exactly five explicit
joint measurement-ranked additions. Matched classical controls use the same
HF reference, selected-space cap, scoring method, and iteration settings.

The required frozen-tail diagnostic is K=500, then K=750 and K=1000 because
the K=500 result had at least two jobs more than 1 mHa ahead. It is classified
strong when at least three jobs exceed 2 mHa, partial when at least one exceeds
1 mHa, and vanishing otherwise. This diagnostic cannot be used as a dynamic
SCI result.

## Gates and claims

Relative to the preserved Tracker HCI endpoint `-116.605425 Eh`, the classical
gate is Gold `<=5 mHa`, Silver `>5` and `<=25 mHa` with smooth convergence,
Bronze `>25` and `<=100 mHa`, and Failed `>100 mHa` after serious backend
effort. A Dice/SHCI build attempt is mandatory in an isolated environment;
failure is recorded as backend unavailable and does not count as a negative
quantum observation.

No protocol setting may be changed after inspecting the primary quantum-seed
comparison. No result may be called quantum advantage without a complete
resource audit, including solver method, classical baseline, physical versus
emulator provenance, and all execution counts.
