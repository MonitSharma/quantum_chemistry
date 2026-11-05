# Phase 0 of the quantum programme, 4 November 2026

The first work packages of the [quantum programme plan](../../research/QUANTUM_PROGRAMME_PLAN.md),
run on `LHC-104-070` from a scratch copy of the new code (`~/phase0_scratch/repo`; per-file SHA-256 in
`code_sha256.txt`). Neither the `quantum_chemistry_main` checkout nor its results were modified. The data
are read through symlinks. 0 HQC spent. All 2Fe–2S teachers here are **oracle lane**.

Code: `chemistry/teacher/` (packages and loader), `chemistry/spinsafe/` (configuration completion and the
masked physical solver), `scripts/phase0/`, and fixtures in `tests/test_phase0_spinsafe.py` (6 passed on the server). Solves ran 4 Nov 18:39 to 5 Nov 02:12.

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

## WP0.2 completion cost (counts)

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

## WP0.3 teacher-sampling control (counts)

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

## WP0.2 solves: gate passed

Physical Hamiltonian on each mask. Completed spaces were solved with a 0.05 S² penalty, which is exact on an
S²-invariant space. Uncompleted spaces were solved with no penalty. Energy, residual and ⟨S²⟩ are
evaluated at zero penalty. All solves converged (Davidson tolerance 10⁻⁸). Truth-curve solves were
warm-started from the teacher (oracle lane; recorded). Exact = −116.60560912042881 Eh;
HI-VQE = −116.6046821 Eh.

| Space | Dimension | Energy (Eh) | − exact (mEh) | − HI-VQE (mEh) | ⟨S²⟩ | Residual (Eh) | Stage 1 |
|---|---:|---:|---:|---:|---:|---:|---|
| top 10⁶, completed | 2,727,183 | −116.6044638249 | 1.145 | +0.218 | 2×10⁻¹⁷ | 8.2×10⁻⁹ | **pass** |
| top 2,727,183, not completed | 2,727,183 | −116.6050319258 | 0.577 | −0.350 | 1.85×10⁻³ | 9.4×10⁻⁹ | fail (spin) |
| top 3×10⁶, completed | 7,846,277 | −116.6053512311 | 0.258 | −0.669 | 2×10⁻¹⁷ | 8.0×10⁻⁹ | **pass** |
| top 7,846,277, not completed | 7,846,277 | −116.6054951795 | 0.114 | −0.813 | 1.97×10⁻⁴ | 9.9×10⁻⁹ | fail (spin) |
| top 10⁷, completed | 23,946,713 | −116.6055780846 | 0.031 | −0.896 | 1×10⁻¹⁷ | 9.2×10⁻⁹ | **pass** |
| top 23,946,713, not completed | 23,946,713 | −116.6055979093 | 0.011 | −0.916 | 1.35×10⁻⁵ | 9.5×10⁻⁹ | fail (spin, narrowly) |

The three completed vectors were replayed in a fresh process (`scripts/phase0/replay_masked_vector.py`:
PySCF `direct_spin1.energy` and `spin_square0` on the embedded vector, plus a closure re-check). Replay Δ is at
most 4×10⁻¹³ Eh and every check passes (`replay/`). **These are the first retained 2Fe–2S states that meet the
full Stage 1 gate.**

What this establishes:

- **Spin completion works.** Completed spaces give exact singlets (⟨S²⟩ ≈ 10⁻¹⁷) that are stationary under the
  physical Hamiltonian. Penalty and physical results now agree, unlike the 6 October and 4 November product spaces.
- **Spin safety costs energy at fixed dimension**: 0.57, 0.14 and 0.02 mEh at 2.7×10⁶, 7.8×10⁶ and 2.4×10⁷. The
  uncompleted spaces spend their slots on high-weight determinants and leave out low-weight spin partners. The
  cost shrinks with size. The uncompleted energies are lower but are not singlets, so they cannot be reported
  as singlet results.
- **Oracle-lane caveat.** The completed 7.8×10⁶ and 2.4×10⁷ singlets lie 0.67 and 0.90 mEh below HI-VQE, but they
  were selected using the exact vector's coefficients. They show what a spin-safe space of that size can
  reach. They are **not** a deployable result or a claim against HI-VQE.

## WP0.3 control solves

Shots drawn from the exact Phase-B state, seed 0 only, completed and solved cold (no teacher warm start).

| Shots | Distinct | Completed dimension | Energy (Eh) | − exact (mEh) | − HI-VQE (mEh) | ⟨S²⟩ | Residual (Eh) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10⁵ | 13,862 | 207,774 | −116.5791091058 | 26.50 | +25.57 | 2×10⁻¹⁶ | 8.7×10⁻⁹ |
| 10⁶ | 64,286 | 751,558 | −116.5960308036 | 9.58 | +8.65 | 2×10⁻¹⁶ | 7.7×10⁻⁹ |
| 10⁷ | 243,591 | 2,269,427 | −116.6026645410 | 2.94 | +2.02 | 8×10⁻¹⁷ | 8.0×10⁻⁹ |

All three are converged singlets. **Even perfect sampling of the exact answer does not reach HI-VQE at 10⁷ shots.**
It is 2.9 mEh above exact, against 1.15 mEh for the top-10⁶ completed space of similar size. Sampling followed by
completion is therefore not enough on its own. A competitive workflow also needs Hamiltonian-driven expansion
from the sampled core, which is Arm A of the four-arm design. A circuit that only reproduces its teacher's
distribution cannot beat this curve.

**Seed spread (5 November).** Seeds 1–4 were solved with the fast backend (16 min for all twelve) and combined
with seed 0. All 15 states are converged singlets that pass the gate (⟨S²⟩ ≤ 3×10⁻¹⁶, residual ≤ 9.1×10⁻⁹ Eh).
Records are in `control_seeds_detlist/` and `bench_detlist/`.

| Shots | Seeds | Mean − exact (mEh) | Std. dev. (mEh) | Range (mEh) | Mean − HI-VQE (mEh) | Completed dimension |
|---:|---:|---:|---:|---:|---:|---:|
| 10⁵ | 5 | 26.359 | 0.183 | 0.466 | +25.43 | 205,491 ± 2,442 |
| 10⁶ | 5 | 9.579 | 0.070 | 0.179 | +8.65 | 747,507 ± 5,176 |
| 10⁷ | 5 | 2.938 | 0.0075 | 0.017 | +2.01 | 2,269,851 ± 6,355 |

The spread is far smaller than the gaps between shot counts and the 2.0 mEh shortfall from HI-VQE, so a single
seed was representative. In later comparisons, a circuit-derived space at 10⁷ shots must beat about 2.94 mEh
above exact by much more than 0.02 mEh.

## Fast solver for sparse spaces (5 November)

The full-grid operator spends a whole 2.4×10⁸-point sigma on every product. That is wasteful for these spaces,
which fill only 0.3–0.5% of the grid formed by the strings they use (about 9,000–12,000 of 15,504 per spin).
A sub-grid variant built on PySCF `selected_ci` was tried and rejected: 180 s per product against 46 s on the
full grid. The new backend `chemistry/spinsafe/detlist.py` builds P H P and P S² P as explicit CSR matrices
over the determinant list. Each determinant enumerates its singles and doubles and looks them up in a
full-grid position table. A fixture test checks every matrix element of both against PySCF on random,
completed and full spaces.

Same three control spaces, `--backend detlist --maxsub 30 --keep 8`, NUMA 3, 18 threads:

| Control | Dimension | Stored couplings | Build | Solve | Before (full grid) | Δ energy vs before |
|---|---:|---:|---:|---:|---:|---:|
| 10⁵ shots | 207,774 | 3.5×10⁷ (0.4 GiB) | 7 s | 3 s | 5,407 s | −1.8×10⁻¹³ Eh |
| 10⁶ shots | 751,558 | 2.5×10⁸ (2.8 GiB) | 22 s | 30 s | 12,374 s | −7×10⁻¹⁴ Eh |
| 10⁷ shots | 2,269,427 | 1.4×10⁹ (15.6 GiB) | 72 s | 101 s | 8,950 s | −2×10⁻¹³ Eh |

That is a 50–540× speed-up, with identical states (all pass the gate). Memory grows at about 600–1,100
couplings per determinant. `make_operator(backend="auto")` therefore uses the CSR backend up to a 64 GiB
budget, roughly 5×10⁶ determinants for 2Fe–2S, and falls back to the full grid above that. Records are in
`bench_detlist/`.

## Arm A: Hamiltonian-driven spin-complete expansion (5 November)

`chemistry/spinsafe/expansion.py` and `scripts/phase0/arm_a_expansion.py` implement the baseline. The loop
repeats four steps:

1. Solve on the current spin-complete space.
2. Take one full-grid sigma to get the exact residual on every outside determinant. This is affordable only
   for 2Fe–2S; N₂ and 4Fe–4S will need a screened version.
3. Score each outside determinant by its Epstein–Nesbet contribution.
4. Add whole spatial patterns, best score per determinant first, doubling the size each step until the
   target is reached.

Every intermediate state was a singlet passing the gate. Results at the control sizes, in mEh, with the
same-size sampling control (5-seed mean) for comparison:

| Run | Lane | Core | Final dimension | E − exact | E − HI-VQE | E + PT2 − exact | Control at that size | Wall |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| canonical orbitals, HF core | deployable | 1 | 205,484 | 164.56 | +163.64 | 154.03 | 26.36 | |
| | | | 747,505 | 93.73 | +92.81 | 82.08 | 9.58 | |
| | | | 2,269,833 | 74.18 | +73.25 | 70.59 | 2.94 | 30 min |
| natural orbitals, HF core | oracle | 252 | 205,459 | 114.21 | +113.29 | 104.09 | 26.36 | |
| | | | 747,489 | 83.22 | +82.30 | 34.13 | 9.58 | |
| | | | 2,269,840 | 2.41 | +1.48 | 0.67 | 2.94 | 22 min |
| natural, 10⁵-shot core | oracle | 207,774 | 747,506 | 4.59 | +3.66 | 1.51 | 9.58 | |
| | | | 2,269,841 | **1.305** | **+0.378** | 0.364 | 2.94 | 11 min |
| natural, 10⁶-shot core | oracle | 751,558 | 2,269,851 | 1.352 | +0.425 | 0.373 | 2.94 | 8 min |

What this establishes:

- **Expansion is worth much more than extra shots.** Starting from the 10⁵-shot core and growing it with the
  Hamiltonian reaches 1.31 mEh above exact at 2.27×10⁶ determinants. Sampling alone reaches 2.94 mEh at the
  same size using 100 times as many shots, and the result is close to the oracle top-K selection (1.15 mEh
  at 2.73×10⁶). A 10⁶-shot core gives no further gain (1.35 mEh). Past about 10⁵ shots, the quality of the
  starting core matters more than the shot count.
- **This greedy schedule fails from a single determinant.** From canonical Hartree–Fock it is still 74 mEh above
  exact at 2.27×10⁶, and its PT2 correction (3.6 mEh) is far smaller than the gap. That indicates
  growth into the wrong electronic basin, not slow convergence. From the natural-orbital HF determinant it
  stays above 80 mEh up to 7.5×10⁵, then escapes to 2.4 mEh. This shows that this particular deterministic
  schedule cannot find the multireference character of 2Fe–2S from one determinant. It is **not** a verdict on
  tuned selected-CI methods, which converge 2Fe–2S with many more determinants and different selection.
- **The deployable classical Arm A is therefore not yet strong.** No deployable run is near HI-VQE at this size.
  The oracle-lane runs show that the missing ingredient is a good multireference core. That is precisely what a
  quantum sampler is meant to supply, and it is also what a cheap classical teacher (low-M DMRG, CASSCF-type
  references) can supply. The fair Arm A competitor must use the best such *deployable* core.
- All energies are variational singlet Rayleigh quotients. The PT2 column is an estimate and is reported
  separately.

Peak memory reached 63 GiB for the canonical run on NUMA 2 (63 GiB free at launch). The full-grid residual,
pattern ids and the CSR matrix together approach a node's capacity at 2.3×10⁶ determinants. Runs
larger than this need one job per node or the screened residual.

## Costs and files

| Job | Wall | Peak RSS | Solves |
|---|---:|---:|---|
| `truth_small` (NUMA 2) | 7.1 h | 12.3 GiB | 4 |
| `truth_large` (NUMA 3) | 3.6 h | 15.9 GiB | 2 |
| `control` (NUMA 1) | 7.5 h | 12.5 GiB | 3 |

About 60 s per Davidson iteration on 18 threads. Each iteration costs a full-grid sigma whatever the selected
dimension, so small spaces are needlessly slow. 80–92 iterations for completed spaces and 144–209 for
uncompleted or cold-started ones. Vectors (44–383 MB each) stay on the server in
`~/phase0_scratch/out/solve_*/`; their hashes are in the `replay/` records. Code run is byte-identical to
commit `a34d09a` plus `replay_masked_vector.py` (`code_sha256.txt`). The manifests record source paths through
the scratch symlinks into `~/quantum_chemistry_main/results/`.
