# [4Fe-4S] spin-projected selected CI with Helios-1 samples

24 December 2026 · 337.2 hardware HQC spent · only the section "Helios-1 hardware result" uses measured shots; all others are simulated or emulated · not submitted anywhere

## Correction: −327.235076 is not the best quantum-sampled energy

"Record" below means the best quantum entry **on the tracker** (IBM/RIKEN, −327.235076). It is not the best published value.
arXiv:2612.29406 (17 December 2026, Table 2) selects 3 M determinants from strings measured on `ibm_phoenix` and reports errors
against −327.248 Eh, which give:

| Published, quantum-sampled strings | E (Eh) | E_P (Eh) |
|---|---:|---:|
| IBM/RIKEN SQD, `ibm_kingston`, 3e10 determinants | −327.23508 | — |
| PrOSCI, `ibm_phoenix`, 3e6 determinants, 10 M shots | −327.23341 | **−327.23686** |

At 3 M determinants our 500-shot emulator pool gives E_P = −327.236018, which is 0.84 mEh **above** that value. The same paper's
−327.24175 (4.8e7 determinants) uses all strings and no quantum samples. A best-quantum-result claim therefore needs
E_P below −327.23686, with more determinants than 3 M.

## Helios-1 hardware result, 500 shots (measured)

Job `baec4515-c7f4-4959-838a-9391c104fcc6`, 24 December 2026, 337.2 HQC. **384 of 500 shots valid (76.8%).** All checks in
`check_shots.py` pass: occupation correlation 0.999 for both spins, every valid string is one the ideal circuit can produce.
The analysis below was fixed in `run_helios1_500.py` before submission.

| Pool, 3.0 M determinants, no DMRG input, carry-over 1,000 | f | E (Eh) | E_P (Eh) |
|---|---:|---:|---:|
| **Helios-1, 384 valid shots** | 0.969 | −327.232763 | −327.236080 |
| Same shots, orbitals shuffled at fixed orbital frequency (one shuffle) | 0.956 | −327.232410 | −327.235720 |
| One reference determinant, no shots | 0.955 | −327.231965 | −327.235266 |
| All strings, no shots | 1.000 | −327.233320 | −327.236642 |

The measured shots are 0.36 mEh below the shuffled ones and 0.81 mEh below the single-determinant pool, and
0.56 mEh above the run with all strings. At this size E_P is below the tracker entry but 0.78 mEh above the published
−327.23686 Eh. 
Four more shuffles were run at 3.0 M after the result was known (unprojected E only). All five shuffled pools are above the measured shots, by
0.21 to 0.53 mEh (mean 0.37, standard deviation 0.13).

### 12.0 M determinants (size chosen before the hardware data were seen)

| Pool | E (Eh) | E_P (Eh) |
|---|---:|---:|
| **Helios-1, 384 valid shots** | **−327.235484** | **−327.238695** |
| Same shots, orbitals shuffled (mean of 5) | −327.234997 | −327.238219 |
| Same shots, orbitals shuffled (lowest of 5) | −327.235222 | −327.238431 |
| One reference determinant, no shots | −327.234467 | −327.237671 |
| All strings, no shots | −327.236415 | −327.239622 |

- E_P is 1.83 mEh below the lowest published quantum-sampled E_P we know of (−327.23686 Eh, arXiv:2612.29406, 3 M determinants, 10 M shots),
  and E is 0.41 mEh below IBM/RIKEN SQD.
- **The larger determinant space makes the difference, not better samples.** At the same 3 M determinants our E_P (−327.236080) is 0.78 mEh above
  that paper's.
- **Both weaker controls also pass −327.23686 Eh in E_P, one of them with no shots.** The measured shots are 0.48 mEh below the mean of five shuffles
  (0.26 to 0.65 mEh, standard deviation 0.15; below all five) and
  1.02 mEh below the single determinant, and 0.93 mEh above selection from all strings. In E, the Helios-1 pool, the
  all-string run and one of the five shuffles (−327.235222) are below IBM/RIKEN SQD.
- It is above classical results: DMRG −327.239395 (IBM/RIKEN, D = 4000) and −327.240044 (ours), and the same paper's −327.24175 without samples.
- Shots, single excitations and the carry-over strings together form the pool. Orbitals and circuit angles come from classical selected CI.
- With five shuffles, beating all of them has a chance probability of 1 in 6 on ranks alone, so the size of the gap is the evidence, not a significance test.
- **The full 12 M projections of the Helios-1 pool and all three original controls are confirmed by independent code** (`check_projection.py`: all configuration pairs compared directly, operators
  applied one at a time, quadrature over spin rotations). Largest differences: E_P 5.2e-10 Eh, E 1.8e-12 Eh, singlet weight 4e-15.
  The four added shuffles were projected with this code only.
  State SHA-256 `cfa10c7e…c21c0c7c`, on the server as `spsci_v2/runs/g12M_helios1.npz`.

## Error-detected version of the circuit (emulator only)

The 72 orbital qubits are encoded in the [[74,72,2]] code with verified state preparation and readout: 84 qubits, 346 two-qubit gates,
two-qubit depth 65 (bare circuit: 72, 188, 22). Official quote: 548 HQC for 500 shots. The syntax check passed.

| Helios-1E run | Shots | X check | Z check | Encoding check | Usable shots | HQC |
|---|---:|---:|---:|---:|---:|---:|
| Noise on, first version | 50 | 14 | 36 | 44 | **6** | 59.28 |
| Noise on, two extra all-qubit flips | 50 | 20 | 37 | 38 | **7** | 60.28 |
| Noise off, two extra all-qubit flips | 20 | 20 | 20 | 20 | 20 | 27.11 |

- Usable means all checks passed and 27 + 27 electrons. The ancilla check passed in every shot.
- The noise model causes the losses: without noise every shot passes, and an exact full-size simulation with four Givens rotations passes
  all checks. Among shots that pass every other test, the X check passes 13 of 52, well below one half. Independent random errors would
  not do that, so some systematic phase error is likely. The extra flips, meant to cancel a common drift, made no clear difference.
- In a small exact case, no single two-qubit error during encoding or readout led to a wrong accepted result. Some paired errors on
  the chemistry gates are undetectable in this code.
- **Not recommended for hardware as it stands.** The emulator suggests about 8 to 9 HQC per usable shot, against 0.88 measured for the bare circuit.
  The bare circuit's kept shots already score 1.14 ± 0.10 against ideal sampling (1 is ideal), so there is no measurable error to remove.

HQC used on 24 December: 337.2 on hardware; 522.1 on Helios-1E, plus a 5 HQC charge shown on a cancelled Helios-2E job.

## Earlier preflight result (simulated shots)

Selecting individual determinants, optimizing the orbitals and projecting onto spin zero reaches
**−327.237036 Eh with 3.0 M determinants**, 1.96 mEh below the best quantum entry on the tracker
(IBM/RIKEN, −327.235076). It is 3.01 mEh above our own DMRG (−327.240044). The run needs no quantum samples.

| Strings the selection may use (3.0 M determinants) | f | E (Eh) | E_P (Eh) | E_P vs record (mEh) |
|---|---:|---:|---:|---:|
| All strings, no shots | 1 | −327.233654 | **−327.237036** | −1.96 |
| New circuit, 2,400 simulated valid shots, with carry-over | 0.985 | −327.233491 | **−327.236868** | −1.79 |
| One reference determinant, no shots, with carry-over | 0.951 | −327.232362 | −327.235705 | −0.63 |
| New circuit, 2,400 simulated valid shots, no carry-over | 0.770 | −327.230488 | −327.233859 | +1.22 |
| One reference determinant, no shots, no carry-over | 0.422 | −327.219253 | not run | — |

- E is the variational energy. E_P is the energy of the same state projected onto S = 0; it is an expectation
  value, so it is also an upper bound. Only E_P beats the record; E does not at this size.
- f is the share of the second-order correction carried by determinants built from the pool. With carry-over, f is
  measured on the 100k state reached in the pool; without it, on the 400k all-string state.
- Every sampled pool also contains all single excitations of its strings. "Carry-over" adds the 1,000 heaviest
  strings per spin from a first 100k solution, and their single excitations.

## Update, same day: the three checks before a paid run

### 1. No DMRG input, and noisy shots (3.0 M determinants)

Localized orbitals from the integrals only, optimized at 400,000 determinants. The circuit was redesigned from a 25,000-determinant
state in this lane. Its 1,500 raw shots are **simulated** with the rough noise model (1,228 valid).

| Strings the selection may use | f | E (Eh) | E_P (Eh) | E_P vs record (mEh) |
|---|---:|---:|---:|---:|
| All strings, no shots | 1 | −327.233320 | −327.236642 | −1.57 |
| Circuit, 1,500 raw noisy simulated shots, with carry-over | 0.978 | −327.232991 | −327.236313 | −1.24 |
| One reference determinant, no shots, with carry-over | 0.955 | −327.231965 | −327.235266 | −0.19 |

The circuit pool is 0.33 mEh above the all-string run and 1.05 mEh below the single-determinant pool. Before carry-over, f is
0.645 for the circuit pool and 0.445 for the single-determinant pool. The projected energy of the 60 leading
determinants of the all-string state was replayed with the December singlet code: difference 7e-13 Eh.

### 2. Tracker rule

The variational page says: "Submissions must provide upper bounds on the ground-state energy." Verified entries need evidence that
the method respects the variational principle. The template also describes the energy as an upper bound. E_P meets this: it is the
energy of a normalized state P|ψ⟩. I found no rule for or against projected energies and no earlier projected entry for this
problem, so the maintainers' view is not known. The page marks an entry as quantum by its quantum runtime; numeric fields must hold
plain numbers.

### 3. Syntax check, price and emulator

- The free Helios-1 syntax check **passed**: 72 qubits, 188 two-qubit gates, two-qubit depth 22.
- Official quotes: 39 HQC for 50 shots, 670 for 1,000, 803 for 1,200, **1,002 for 1,500**. The earlier 900 HQC was our estimate and was too low.
- The compiled QIR program was interpreted locally on 8 random 10-qubit cases and gives the simulator's distribution (difference 2e-15).
- **Helios-1E emulator test, 50 shots with the emulator's noise model: passed** (38.22 HQC, job `bdfb36da-ed92-44fa-b5cc-b7cb87ce74c7`).
  40 of 50 shots have 27 + 27 electrons (80%). Orbital occupations of the valid shots correlate with the ideal circuit at 0.995 (alpha)
  and 0.997 (beta), and every valid string is one the ideal circuit can produce. Pass criteria were written before the data were seen
  (`check_shots.py`). The test exposed two readout problems, both fixed in `nexus_check.py`: Helios-1E labels bits `RESULT`, which the
  November parser ignored, and the second result chunk repeats the first shot (one exact copy dropped).
- Two Helios-2 jobs (syntax check and emulator) were cancelled while queued; the emulator job shows a 5 HQC charge.

### 4. 500 shots on the Helios-1E emulator, and the shot count

Job `70207628-bd5f-4d92-8d6a-db027238fe1b`, 337.2 HQC, **passed**. 350 of 500 shots are valid (70%), below the 82% of the rough model.
November's Helios-1 hardware kept 78.8% (394 of 500) on a 188-gate circuit. Occupation correlation with the ideal circuit is 0.999 for
both spins. Before carry-over f is 0.478, against 0.451 and 0.461 for two rough-model draws of 500 raw shots.

| Shots used in the pool (3.0 M determinants, no DMRG input, with carry-over) | f | E (Eh) | E_P (Eh) | E_P vs record (mEh) |
|---|---:|---:|---:|---:|
| 500 emulator shots, 350 valid | 0.964 | −327.232697 | −327.236018 | −0.94 |
| 1,050 valid simulated shots (1,500 raw at 70%) | 0.978 | −327.232984 | −327.236305 | −1.23 |

Going from 500 to 1,500 raw shots gains 0.29 mEh for about 664 more HQC (official quote for 500 shots: 338). Leading-determinant
replays of both states agree with the December singlet code to 2e-12 Eh. Emulator spending in total: 375.42 HQC, plus a 5 HQC charge
shown on a cancelled Helios-2E job.

## What this means for a quantum submission

- **A hybrid entry below the current record looks feasible for about 338 HQC** (500 raw shots, section 4). 1,200 valid shots give nearly the
  same coverage as 2,400 (f = 0.824 against 0.840 before carry-over).
- **The shots are not what makes it work.** Selection without samples is 0.17 mEh lower than with the circuit, and a
  pool grown from one determinant also beats the record. The circuit gains 1.16 mEh over that single-determinant pool.
- **The circuit is classically simulable** (each spin register evolves alone), so it cannot support an advantage claim.
- Directly sampled strings alone cannot work at this budget: 3,000 perfect shots of the state give f = 0.019.

## Was this done before?

Checked by searching all 447 tracked Markdown files and reading the closest matches.

| Ingredient | Earlier 4Fe-4S work | Status before today |
|---|---|---|
| Orbital optimization | M2c, up to 10.24 M determinants, −327.125239 | Done, but on full alpha × beta string products |
| Individually selected determinants | TrimCI, 10,000 determinants, −327.042702 | Only at small size |
| Spin projection onto S = 0 | 370 measured determinants, −326.868104 | Only at 370 determinants |
| Pool coverage f, circuit scored by f | — | Not done |

M2c stalled because of the product space, not the orbitals: 25,000 individually selected determinants already give
−327.199 to −327.208.

## Why the November Helios-1 shots cannot be reused

Their circuit started from iron d counts of 7, 6, 6, 7. The optimized state has 5.8, 5.5, 5.5, 5.8, with about 2.8 more
electrons on the ligands. In the matching spin pairing the 394 valid shots give f = 0.00007, or 0.098 with single
excitations. Three orbital-frequency-preserving shuffles did slightly better (0.115 to 0.125).

## New circuit (built, not submitted)

72 qubits, 188 ZZ gates, two-qubit depth 22, about 0.67 HQC per shot (official quote; our fitted formula gave 0.60). It applies 47 Givens
rotations per spin to the determinant with iron d counts 6, 5, 5, 6, with angles from a 25,000-determinant classical
state. The gate-level circuit matches the simulator on 10 random 10-qubit cases.

| Pool (1,500 raw shots, 3 seeds) | f | E at 100k (Eh) | f after carry-over |
|---|---:|---:|---:|
| Noiseless circuit | 0.809–0.820 | −327.21792 to −327.21815 | 0.983–0.984 |
| Rough noise model, about 1,200 valid | 0.793–0.811 | −327.21772 to −327.21797 | 0.981–0.983 |
| Random excitations of the same rank, no circuit | 0.665–0.700 | −327.21410 to −327.21546 | 0.969–0.977 |

## Spin pairings and starting orbitals at 100k determinants

| Start | Pairing | E (Eh) | E_P (Eh) |
|---|---|---:|---:|
| DMRG natural orbitals (P2b) | 12\|34 | −327.219145 | −327.222110 |
| Localized orbitals, no DMRG input | 12\|34 | −327.218419 | −327.221326 |
| P2b / localized / broken-symmetry UHF | 13\|24 | −327.2112 to −327.2116 | −327.2155 to −327.2160 |
| Localized orbitals (stopped early) | 14\|23 | −327.169 | — |

## Checks

- `test_spsci.py`: energies, density tensors, projector, second-order correction, selection and orbital gradient against
  an independent second-quantized construction (5 orbitals). PASS.
- Variational energy of a 25,000-determinant state replayed with `chemistry/spinsafe/sparse.py`: difference 7e-10 Eh.
- Projected energy of the 60 leading determinants of the circuit-pool state replayed with the December singlet code:
  difference 1.5e-12 Eh. The full 3 M projection has **not** been replayed by separate code.

## Open

1. The 3 M projections have been replayed by separate code only for their leading determinants. The 12 M ones are fully confirmed.
2. Whether the tracker accepts a projected energy is the maintainers' decision and has not been asked.
3. Any submission must state that orbitals and circuit angles come from classical selected CI, and give the control energies.

## Files

Code: `scripts/fe4s4_swarm/spsci/`. Results and logs: `results/fe4s4_swarm/spsci_v1/`. The 3 M states (72 MB each) are on
the SMU server in `~/swarm_runs/fe4s4/spsci_v2/runs/`. Method after PrOSCI (arXiv:2612.29406), independent CPU code.
No-DMRG states: `er3M_full.npz`, `er3M_circ.npz`, `er3M_refSD.npz` in the same directory. Encoded circuit: `encoded_circuit.py`, `nexus_encoded.py`,
`test_qir_encoded.py`, `test_encoded_full.py`. Hardware run: `run_helios1_500.py`. Submission-check code: `nexus_check.py`
(refuses real hardware) and `test_qir.py`.
SHA-256 (P2b lane): all-string state `1c9dc7fa…a4caf`, circuit-pool state `598de5de…91f7`.
