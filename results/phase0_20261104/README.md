# Phase 0 of the quantum programme, 4 November 2026

The first work packages of the [quantum programme plan](../../research/QUANTUM_PROGRAMME_PLAN.md),
run on `LHC-104-070` from a scratch copy of the new code (`~/phase0_scratch/repo`; per-file SHA-256 in
`code_sha256.txt`). Neither the `quantum_chemistry_main` checkout nor its results were modified. The data
are read through symlinks. 0 HQC spent. All 2Fe–2S teachers here are **oracle lane**.

Code: `chemistry/teacher/` (packages and loader), `chemistry/spinsafe/` (configuration completion and the
masked physical solver), `scripts/phase0/`, and fixtures in `tests/test_phase0_spinsafe.py` (6 passed on the server).

## WP0.1 teacher packages: gate passed, 5 of 5

Each manifest pins the source vector, basis and FCIDUMP hashes, and each was re-evaluated in a fresh
process with PySCF (`direct_spin1.energy`, `spin_square0`). The support residual was recomputed with the
new masked `contract_2e` operator, which shares no code with `psci`.

| Teacher | Energy (Eh) | Δ vs record | ⟨S²⟩ | Support residual (Eh) | Support spin-closed |
|---|---:|---:|---:|---:|---|
| Phase-B full, natural orbitals | −116.6056091204303 | 1.5×10⁻¹² | 6.0×10⁻¹¹ | 9.86×10⁻⁸ (full space) | yes |
| Stage A natural 10,000, physical | −116.6054906716 | < 10⁻¹¹ | 7.83×10⁻⁴ | 9.200422×10⁻⁹ (psci: 9.200426×10⁻⁹) | **no** (1.0×10⁸ → 1.79×10⁸) |
| Stage A natural 10,000, penalized | −116.6054888038 | < 10⁻¹¹ | 2.22×10⁻⁴ | 1.35×10⁻³ | no |
| Stage A natural 7,000, physical | −116.6047621806 | < 10⁻¹¹ | 3.02×10⁻² | 8.81×10⁻⁹ | no (4.9×10⁷ → 1.17×10⁸) |
| Stage A natural 7,000, penalized | −116.6047286216 | < 10⁻¹¹ | 1.69×10⁻³ | 3.69×10⁻³ | no |

The WP0.1 gate checks that the records are reproduced, not that the states are good. The penalized vectors
reproduce their large physical residuals, as they should. The closure test confirms the closeout's
diagnosis: none of the Stage A supports is configuration complete.

## WP0.2 completion cost (counts; solves running)

Completion = every kept spatial pattern carries all C(k, k/2) Ms = 0 spin distributions of its k open shells.
Full space: 240,374,016 determinants.

| Selection (Phase-B teacher) | Selected | Teacher weight | Completed | × | Weight after completion |
|---|---:|---:|---:|---:|---:|
| top 10⁵ by \|c\| | 100,000 | 0.981354 | 303,909 | 3.04 | 0.988103 |
| top 10⁶ | 1,000,000 | 0.998253 | 2,727,183 | 2.73 | 0.999047 |
| top 3×10⁶ | 3,000,000 | 0.999619 | 7,846,277 | 2.62 | 0.999815 |
| top 10⁷ | 10,000,000 | 0.999954 | 23,946,713 | 2.39 | 0.999982 |
| top 3×10⁷ | 30,000,000 | 0.999997 | 61,624,651 | 2.05 | 0.999999 |
| Stage A S × S (natural 10,000) | 100,000,000 | (1) | 179,156,382 | 1.79 | — |

Completion multiplies the dimension by 2–3. The open-shell patterns with 8 and 10 singly occupied orbitals
(70 and 252 distributions each) dominate. Completing the Stage A product space gives 75% of the full space,
so it is not a useful selected space. Completed top-K spaces are the useful ladder.

## WP0.3 teacher-sampling control (counts; solves running)

Ideal shots drawn from the Phase-B joint |c(α,β)|², 5 seeds, mean (spread across seeds is < 1%).

| Shots | Distinct determinants | Weight | Completed | Weight after completion |
|---:|---:|---:|---:|---:|
| 10³ | 505 | 0.646 | 8,146 | 0.816 |
| 10⁴ | 2,522 | 0.819 | 47,594 | 0.904 |
| 10⁵ | 13,757 | 0.901 | 205,491 | 0.965 |
| 10⁶ | 64,131 | 0.960 | 747,507 | 0.989 |
| 10⁷ | 243,825 | 0.987 | 2,269,851 | 0.997 |

Even perfect sampling of the exact state discovers few distinct determinants: 10⁷ shots give 2.4×10⁵.
Completion is the main source of weight at every shot count. For reference, the top 10⁶ completed reaches
0.99905 with 2.7×10⁶ determinants.

## Running (launched 18:39–18:40 local server time, `~/phase0_scratch/logs/`)

| Job | PID (wrapper) | NUMA | What |
|---|---:|---:|---|
| `truth_small` | 409767 | 2 | completed top 10⁶, 3×10⁶ vs uncompleted top-K at the same dimension |
| `truth_large` | 409768 | 3 | completed top 10⁷ vs uncompleted top 23,946,713 |
| `control` | 409769 | 1 | teacher-sampling control at 10⁵, 10⁶, 10⁷ shots, seed 0, cold start |

Completed spaces are solved with a 0.05 S² penalty (exact on an S²-invariant space). Uncompleted spaces are
solved with no penalty. The physical energy, physical projected residual and ⟨S²⟩ are evaluated afterwards
at zero penalty, and each state is checked against the Stage 1 tolerances (residual < 10⁻⁷ Eh,
|S²| < 10⁻⁵). Truth-curve solves are warm-started from the teacher, which is allowed in the oracle lane and
recorded. Control solves are not. About 60 s per Davidson iteration on 18 threads.
