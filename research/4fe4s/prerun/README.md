# 4Fe–4S pre-run experiments (6 October 2026)

Cheap, workstation-scale experiments to understand CAS(54e,36o) before any
production solve. Everything here ran on a 20-core laptop (WSL, 15 GiB) in a
few hours. Nothing here is a converged or certified energy.

**Headline.** In Edmiston–Ruedenberg localized orbitals, spin-adapted DMRG at
M = 400 reaches **−327.21534 Eh** (retained-state RDM energy −327.21526 Eh).
That is 40 mEh below the QAT TrimCI entry (−327.175 Eh), 172 mEh below the
project's previous best variational value, and 32 mEh above the best published
finite DMRG (EMO-DMRG, D = 20,000). The same DMRG in the tracker's canonical
orbitals stays trapped 390–1,000 mEh higher. Orbital choice, not solver size,
was the missing piece.

![Energy ladder](../figures/prerun_energy_ladder.png)

## Hamiltonian identity (resolved)

| File | SHA-256 | Note |
|---|---|---|
| Live QAT file, `data/variational-problems/hamiltonians/4fe_4s/4fe_4s_54e_36o.fcidump` (fetched 6 Oct) | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` | LF line endings; used for every result here |
| Server copy `~/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt` | `4ef1d575…` | Identical bytes |
| Manifest "live" hash | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` | Exactly the same file with CRLF line endings |

The "historical vs live" mismatch recorded in
`results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json` is a line-ending
artefact, not a different Hamiltonian. `ECORE = 0`; all orbitals carry
`ORBSYM = 1` (C1).

## Experiments

| ID | Script | Question | Result |
|---|---|---|---|
| E1 | `e1_structure.py` | What are the 36 orbitals? | 20 compact orbitals (J_ii 0.70–0.86 Eh) in four Fe 3d sites of five; 4 thiolate S orbitals each on one Fe; 12 μ3-S orbitals each bridging three Fe. Inter-site exchange ≤ 0.8 mEh. RHF −326.54742 Eh; the FCIDUMP orbitals are canonical RHF (Fock off-diagonal 2e-6). |
| E2 | `e2_broken_symmetry.py` | Mean-field landscape | Best broken-symmetry UHF determinant **−327.08987 Eh** (⟨S²⟩ 8.74), already 47 mEh below the project's 10k-determinant TrimCI. Fe-pair patterns differ by up to 6 mEh; the ferromagnet (MS = 9) is 14.5 mEh higher. Verified by Slater–Condon in the FCIDUMP basis to 3e-13 Eh. |
| E3 | `e3_dmrg_bases.py` | Which orbitals make DMRG work? | See table below. Localized orbitals win by 100–1,000 mEh at equal M. |
| E4 | `e4_spin_ladder.py` | How close are other spin states? | See E4 section. |
| E5 | `e5_reduced_models.py` | Can the ligands be frozen? | See E5 section. |
| E6 | `e6_csf_compactness.py` | How compact is the singlet? | Not compact in any basis: in localized orbitals the largest CSF weight is < 0.001 and 3,948 CSFs with \|c\| > 0.005 hold 32% of the weight. |

### E3 — DMRG basis pilots (SU(2), S = 0, two zero-noise sweeps per stage)

| Basis | M = 100 (Eh) | M = 200 (Eh) | M = 400 (Eh) | dw at 400 | Orbitals with 0.1 < n < 1.9 |
|---|---:|---:|---:|---:|---:|
| ER-localized, Fiedler order | −327.17055 | −327.19754 | **−327.21534** | 2.7e-4 | 20 |
| UHF natural orbitals, Fiedler | −326.56465 | −326.63774 | −327.11381 | 2.4e-3 | 18 |
| Canonical RHF, Fiedler | −326.77442 | −326.80171 | −326.82443 | 7.1e-4 | 5 |
| Canonical RHF, FCIDUMP order | −325.65670 | −325.94541 | −326.21119 | 1.7e-3 | 10 |

The canonical runs end above the single broken-symmetry determinant: they
are trapped in a nearly closed-shell state (leading CSF weight 0.30 against
< 0.001 for the localized state). A linear fit of the three localized points
against discarded weight gives about −327.245 Eh; three small-M points make
that a rough consistency check with the literature, not an estimate to quote.

![DMRG bases](../figures/prerun_dmrg_bases.png)

![Orbital structure](../figures/prerun_orbital_structure.png)

Peak memory 7.5 GiB at M = 400; one four-sweep stage took 8.5 min on 10 threads.

### E4 — spin ladder and Fe–Fe spin coupling (localized basis, M = 100 → 200)

| Total spin S | Energy at M = 200 (Eh) | Above S = 0 (mEh) | Trust |
|---:|---:|---:|---|
| 0 | −327.19736 | 0 | Checked: Σ⟨s_i·s_j⟩ = 6e-14, RDM energy within 5e-5 Eh |
| 1 | −327.17889 | 18.5 | Not converged |
| 2 | −327.17325 | 24.1 | Not converged |
| 3 | −327.17121 | 26.2 | Not converged |
| 4 | −327.17498 | 22.4 | Not converged |
| 9 | −327.18989 | 7.5 | Simple high-spin state; dw 1.7e-4 |

The ferromagnetic S = 9 state lands only 7.5 mEh above the singlet, but
S = 1–4 come out higher than S = 9. That ordering is unphysical for
antiferromagnetically coupled Fe pairs, so the intermediate spins are trapped
or unconverged at M = 200 from random starts. A trustworthy spin ladder is
plan phase P3, not a pre-run result.

The singlet's spin structure is clear. Site–site ⟨S_A·S_B⟩ from the 2-RDM:

| | Fe1 | Fe2 | Fe3 | Fe4 | S ligands |
|---|---:|---:|---:|---:|---:|
| Fe1 | 5.93 | **+3.92** | −4.77 | −4.80 | −0.28 |
| Fe2 | | 6.05 | −4.83 | −4.85 | −0.29 |
| Fe3 | | | 5.96 | **+3.92** | −0.28 |
| Fe4 | | | | 6.02 | −0.29 |

Each Fe carries a local spin of 1.99–2.01 (from ⟨S_A²⟩ = s(s+1)) and about
6.0 d electrons. Fe1–Fe2 and Fe3–Fe4 couple ferromagnetically, and the two
pairs couple antiparallel. The lowest broken-symmetry UHF solution instead
aligns Fe1 with Fe3, so DMRG and UHF disagree on the spin basin: another
reason to run P3 from several initial states.

### E5 — ligand-frozen reduced models

| Model | Frozen orbitals | Qubits (JW) | Energy (Eh), M = 400 | Above full M = 400 (mEh) | dw |
|---|---|---:|---:|---:|---:|
| CAS(22e,20o) | 16 ER-localized ligands | 40 | −326.40795 | +807 | 4.6e-6 |
| CAS(30e,24o) | 12 ligands with RHF-localized occupation > 1.8 | 48 | −326.84779 | +367 | 1.1e-4 |
| CAS(22e,20o) | 16 most-occupied DMRG natural orbitals | 40 | −326.60375 | +612 | 1.8e-3 |
| CAS(30e,24o) | 12 most-occupied DMRG natural orbitals | 48 | −326.57753 | +638 | ≈2e-3 |

The localized freezes are converged and cost 0.37–0.81 Eh. The
natural-orbital freezes are not converged (the larger model even lies above
the smaller), so their numbers are upper bounds on the reduced-model energy
and their true cost is open. Either way, a 40–48 qubit Fe-d model built by
freezing sulfur orbitals is not a faithful stand-in for the full cluster.

![Spin ladder and reduced models](../figures/prerun_spin_and_reduced_models.png)

![CSF compactness](../figures/prerun_csf_compactness.png)

## Reproduce

```bash
export FE4S4_FCIDUMP=/path/to/4fe_4s_54e_36o.fcidump   # LF bytes, SHA-256 4ef1d575…
PY=python bash research/4fe4s/prerun/run_all.sh          # E1–E6, about 2 h on 20 cores
python research/4fe4s/prerun/make_figures.py              # figures/prerun_*.png
python scripts/reporting/build_4fe4s_readme_figures.py    # README landscape SVG
```

Environment used: Python 3.12, numpy 2.5, pyscf 2.14, block2 (pip), WSL
Ubuntu 26.04, 20 CPUs. DMRG scratch goes to `/root/fe4s4/scratch_*` and is
not committed; `results/*.json` and the small `.npz` files are.
