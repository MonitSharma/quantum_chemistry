# 370 measured vs 370 Hamiltonian-picked configurations, Fe₄S₄ 72q (16 Dec 2026)

**Question.** Do the 370 distinct determinants measured on Helios-1 (job `5f665668-d0e7-480c-a24c-b08e01b357c8`) beat 370 configurations chosen from the Hamiltonian alone? All arms use the same solver and the same expansion rule. No new shots were taken.

**Answer.** No. At 370 configurations, the Hamiltonian-only set lowers the energy about 2.5× as much as the measured set does, and it stays ahead after the same expansion at every size tested. The measured set does beat shuffles that keep each orbital's occupation frequency, so the joint patterns in the shots carry real but small information.

## Setup

- **Hamiltonian:** `fe4s4_p2b.fcidump`, sha `ba283801…`, 54e/36o. **Shots:** `track_a1_fe4s4_72q_helios1_500shots_dedup.npz`, sha `2f4f5e8f…`.
- **Solver:** Rayleigh–Ritz over the exact singlet projections of the determinants. It is the same construction as `scripts/hardware/cubane_hardware_singlet_energy.py`, whose helpers are imported.
- **Arms:**
  - **A, measured:** the 370 particle-valid distinct determinants.
  - **B_K, Hamiltonian-picked, zero samples:** the FastUHF product-space PT2 ladder used for the Kingston "H" control. It grows from the Helios circuit's own reference determinant up to K×K, then keeps the 370 spatial occupations with the largest CI weight.
  - **C_occ, shuffled:** checkerboard swaps on the α and β occupation matrices. They keep each shot's electron counts and each orbital's occupation frequency. 10 seeds.
  - **C_rand:** uniformly random 27/27 determinants. 5 seeds.
- **Expansion, the same for every arm:**
  - Seeds: |c| ≥ 10⁻³ in the arm's 370 Ritz vector, at most 64.
  - Candidates: all singles and doubles of the seeds whose spatial occupation is new.
  - Ranking: Epstein–Nesbet PT2 score with raw determinant elements, adding the top 370, 1110 or 3330 occupations.
- **Script:** `scripts/hardware/cubane_370_hamiltonian_control.py`. The rules were fixed in `protocol.json` before the run.
- **Checks:**
  - Arm A reproduces the archived −326.8681043 Eh (difference 2×10⁻¹³ Eh).
  - FastUHF and `joint_matrix_element` agree to 2×10⁻¹³ Eh on a 4×4 product space.
  - All residuals are below 10⁻⁹ Eh, and the symmetry spot-checks pass.

## Results at 370 configurations

Gaps are measured to DMRG M3000 at −327.240044 Eh. "Lowering" is measured from the circuit's reference determinant alone, singlet-projected, at −326.774333 Eh (gap 465.71 mEh).

| Arm | Energy (Eh) | Gap (mEh) | Lowering (mEh) |
|---|---|---|---|
| B_K64, Hamiltonian-picked | −327.011444 | 228.60 | 237.1 |
| B_K32, Hamiltonian-picked | −326.985138 | 254.91 | 210.8 |
| **A, measured Helios** | **−326.868104** | **371.94** | **93.7** |
| C_occ with the reference included, 10 seeds* | mean −326.7929 | mean 447.1 (best 426.9) | about 18.6 |
| C_occ as drawn, 10 seeds | mean −326.7055 ± 0.0685 | mean 534.5 (best 444.8) | n/a |
| C_rand, 5 seeds | mean −325.0199 | about 2220 | n/a |

\*The reference determinant is the most frequent shot (8 counts). A and B both contain it. Only 3 of the 10 shuffles kept it, so the matched comparison swaps it into the other 7 (`reference_check.txt`). Without this correction, A's lead over the shuffles (163 mEh) is mostly the reference itself. Matched, A leads by about 75 mEh on average and by 55 mEh over the best shuffle.

A and B_K64 share only 29 of their 370 occupations.

## Results after the same expansion

| Arm | 740 | 1480 | 3700 |
|---|---|---|---|
| B_K64 | 192.15 | 174.48 | 156.72 |
| B_K32 | 193.31 | 175.04 | 157.99 |
| **A, measured** | **212.51** | **191.17** | **172.48** |
| C_occ s0 / s1 / s2 † | 306.9 / 295.8 / 327.8 | 292.2 / 280.5 / 312.6 | 274.4 / 258.5 / 287.3 |
| C_rand s0 | 1033.2 | 1019.7 | 976.8 |

All values are gaps to DMRG M3000 in mEh. B's lead over A shrinks from 143 mEh at 370 to about 20, 17 and 16 mEh at 740, 1480 and 3700, but it never reverses.

†These three shuffle seeds lack the reference determinant, so their expansion rows are not a matched control.

## Caveats

- **Representation.** Only this one representation was tested: the p2b orbitals, singlet projection, and one representative determinant per spatial occupation.
- **Expansion ranking.** The PT2 score uses raw determinant elements as a proxy, because the basis functions are singlet projections rather than determinants.
- **Classical work for arm B.** Arm B's selection used product-space solves up to 4,096 determinants. That is seconds of classical work, but more than A's single 370-dimensional solve.
- **Comparison with Kingston.** The B/A ratio (about 2.5×) matches the earlier Kingston control (128.2 vs 52.1 mEh at K=2048). The circuit, orbitals and sizes all differ.
- **Run location.** The server run directory is `/home/hclau/scratch/born370_20261216/repo/results/cubane_370_hamiltonian_control_20261216`. The two failed launches are kept in `failed_launch1/` and `failed_launch2/` there. They stopped on an over-strict assertion: a matrix with no off-diagonal pairs to spot-check.
