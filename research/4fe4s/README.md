# 4Fe–4S · CAS(54e,36o)

## A. What is the problem?

The 4Fe–4S cubane is a mixed-valence iron–sulfur model with a large,
strongly correlated active space. The research priority is to establish a
scalable classical baseline before judging quantum or hybrid results.

## B. Benchmark definition

| Quantity | Value |
|---|---|
| Active space | CAS(54 electrons, 36 spatial orbitals) |
| Spin populations | `Nα = Nβ = 27`, hence `MS = 0` |
| Fixed-`MS` determinant count | `C(36,27)^2 = 8,862,957,169,158,400` |
| Hamiltonian ID | `4fe_4s_54e_36o` |
| FCIDUMP SHA-256 (live QAT file, LF) | `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53` |
| Same file with CRLF line endings | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

Equal alpha and beta populations specify `MS = 0`, not total spin `S = 0`.
The desired singlet state must be checked with a spin-adapted method or an
explicit spin diagnostic such as `⟨S²⟩`. The determinant count above is for the
fixed-population sector and includes multiple total-spin sectors.

The two hashes are one Hamiltonian: hashing the live tracker file after
converting LF to CRLF reproduces `6ab501c8…` exactly (checked 6 October 2026).

## C. Current answer

### Server baseline P1 (6–7 October 2026) — gate G1 passed

SU(2) DMRG in ER-localized orbitals on the SMU server reached **−327.2369974 Eh at M = 2,000**
(lane A, random singlet start), polished and replayed in a fresh process to 7e-13 Eh. That is
**62.0 mEh below the QAT TrimCI entry**, and 2.6–10.0 mEh above the published finite DMRG and
TrimCI+COO values. It passes gate G1 (≤ −327.230 Eh, replayed, singlet). A three-point fit
against discarded weight gives about −327.244 Eh, indicative only. Lane B, started from the
pre-run occupations, stopped at M = 1,000 by its memory gate 10 mEh higher with 18 instead of
20 open natural orbitals, a likely different spin basin. M = 2,000 needed 160 GiB.
[Records](../../results/server_campaigns_20261006/README.md).

P2 (split-localized natural orbitals from lane A, M = 500 → 3,000) and a P3 spin-coupling
check of both lanes started on 7 October.

### Pre-run findings (6 October 2026)

Six workstation experiments ([full report](prerun/README.md)) reached a new
best project energy and identified what blocked earlier attempts:

- **SU(2) DMRG in Edmiston–Ruedenberg localized orbitals reaches
  −327.21534 Eh at M = 400** on a laptop: 40 mEh below the QAT TrimCI
  entry and 172 mEh below the K = 10k value below. It is exploratory: not
  replayed and not converged in M.
- **Canonical orbitals were the obstacle.** The same DMRG in the tracker's
  canonical RHF orbitals stays trapped 390–1,000 mEh higher, and a single
  broken-symmetry UHF determinant (−327.0899 Eh) already beats the
  10k-determinant selected space.
- **Structure:** 20 Fe 3d orbitals in four sites of five, 4 thiolate and 12
  bridging sulfur orbitals. The DMRG singlet couples two ferromagnetic Fe
  pairs antiparallel, with local Fe spins near S = 2.
- **No shortcuts:** the singlet has no CSF with weight above 0.001, and
  freezing 16 or 12 localized ligand orbitals costs 0.81 or 0.37 Eh.

![Pre-run energy ladder](figures/prerun_energy_ladder.png)

![DMRG convergence by orbital basis](figures/prerun_dmrg_bases.png)

### Canonical project result (unchanged until replay)

The strongest project result is a variational eigenpair in a frozen
10,000-determinant selected space:

| Property | Value |
|---|---:|
| Energy | **−327.0427023211641 Eh** |
| Strict replay residual | `5.03e−13` |
| Selected-space result variational? | Yes |
| Full-CAS certified? | No |
| EN-PT2 diagnostic | `−327.0724849889 Eh`, nonvariational |
| DMRG pilot | `M=500`; no promoted energy |
| Programme state | `classical_first_hold` |

The local directory name `full_trimci_coo` and historical method label
`full-COO` do not indicate use of the 2026 **Core-Optimized Orbitals** (COO)
procedure. No orbital change was made for this project result.

### Energy context

The accepted QAT entries remain useful as a tracker reference: TrimCI at
`−327.175 Eh` (about `6.2×10⁷` determinants) and SQD at `−326.913 Eh`. The
strict project result is 132.298 mHa above the accepted TrimCI reference. The
project's PT2 estimate is lower but cannot be used as a variational bound.

Recent papers report lower finite energies in this nominal CAS(54e,36o):

- Li–Chan's `D=4,000` DMRG value, `−327.2396369 Eh`, was explicitly described
  as unconverged.
- TrimCI+COO reports `−327.242156 Eh` at `5.12×10⁹` determinants for the BS1
  basin.
- GPU SU(2)-DMRG reports `−327.24466 Eh` at `D=12,288`.
- EMO-DMRG reports `−327.247036 Eh` at `D=20,000` for BS3, the strongest
  finite variational value identified in the sources reviewed here.

These are contextual literature results, not canonical project references.
The calculations differ in spin basin and orbital treatment; their integral
files, core-energy conventions, and electronic states have not been matched
to the branch's FCIDUMP. The `−327.248858 Eh` BS3 EMO-DMRG estimate and other
reported limits are extrapolations, not variational calculations. An older
TrimCI extrapolation near `−327.263 Eh` also differs materially from newer
large-D estimates and should not be advertised as a settled ground-state
energy.

![Reported energy landscape relative to the accepted QAT TrimCI entry](figures/readme_energy_landscape.svg)

The literature TrimCI+COO trajectory provides a useful example of scale and
orbital optimization, but belongs to a different reported BS1 calculation:

![Fourteen finite TrimCI+COO variational results versus determinant count](figures/readme_coo_convergence.svg)

The plotted values come from [Zhang and Otten, arXiv:2605.22977](https://arxiv.org/abs/2605.22977), including Supplementary Table S8. Its variational series spans 10⁶ to 5.12×10⁹ determinants; the paper's `−327.2441 Eh` fit is shown separately as an extrapolation.

## D. What methods did we try?

| Method | Best project energy (Eh) | Outcome |
|---|---:|---|
| SU(2) DMRG, ER-localized orbitals, server P1 | **−327.2369974** | M = 2,000, replayed; gate G1 passed |
| SU(2) DMRG, ER-localized orbitals (pre-run) | −327.21534 | M = 400 laptop, not replayed |
| SU(2) DMRG, canonical RHF orbitals (pre-run) | −326.82443 | Trapped at M = 400; dropped |
| Broken-symmetry UHF (pre-run) | −327.08987 | One determinant; diagnostic and initial states |
| TrimCI full-COO, K = 10,000 | −327.04270 | Strict selected-space replay; superseded |
| EN-PT2 on K = 10,000 | −327.07248 | Non-variational diagnostic |
| Ligand-frozen CAS(22e,20o) / CAS(30e,24o) (pre-run) | −326.84779 best | 0.37–0.81 Eh above full space; not faithful |

The full ranking with reasons is in [METHODS.md](METHODS.md).

## E. What did we learn?

- Orbitals decide whether DMRG works here: localized orbitals beat canonical ones by 390–1,000 mEh at equal M.
- A canonical-orbital selected space of 10,000 determinants is worse than one broken-symmetry determinant.
- The singlet is spread over very many CSFs, and the sulfur ligands cannot be frozen, so sampling and small-qubit models need a measured size budget first.
- Spin basins are close: DMRG and UHF prefer different Fe pairings.

### Scientific context

The challenge is not only the nominal Hilbert-space size. The many open-shell
orbitals lead to strong multireference character, and distinct local spin
couplings can produce low-energy competing basins. The foundational
Fe–S-cluster work emphasized dense low-lying states and metal-centered
`d→d` excitations that simple spin-only models may omit ([Sharma et al.,
2014](https://doi.org/10.1038/nchem.2041)).

For future AFQMC or SQD work, the trial needs the important configurations,
their relative phases, and the correct spin structure. A low trial energy by
itself is not enough; overlap decay and sampling bias can make a stochastic
energy spuriously low.

## Next gate

P1 passed gate G1 on 7 October. Next are P2 (a second orbital set and a
four-point extrapolation, running) and P3 (spin basins; the lane B check is
running). Gate G2 asks two orbital sets to extrapolate within 2 mEh. Literature Hamiltonians still need an integral-by-integral audit,
including the core-energy convention, before their energies count as direct
references. Quantum work stays behind gate G4.

## F. Evidence

- [Pre-run experiments, 6 October 2026](prerun/README.md)
- [Canonical project state](../../results/project_state/CANONICAL_STATUS.json)
- [Hamiltonian manifest](../../results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Strict selected-space certification](../../docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md)
- [Canonical results and claim boundaries](RESULTS.md)
- [Status and certification gate](STATUS.md)
- [Classical-first plan](PLAN.md)
- [Methods](METHODS.md)
- [Reproduction guide](REPRODUCE.md)
- [QAT TrimCI issue #58](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker/issues/58) · [QAT SQD issue #8](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker/issues/8)
- [Zhai et al., arXiv:2601.04621](https://arxiv.org/abs/2601.04621) · [Legeza et al., arXiv:2603.28648](https://arxiv.org/abs/2603.28648)
- [Danilov et al., ph-AFQMC trial-state study, arXiv:2605.03981](https://arxiv.org/abs/2605.03981)
- [Li & Chan, 2017 Fe–S model and spin-projected MPS](https://doi.org/10.1021/acs.jctc.7b00270)

Rebuild the README figures with:

```bash
python scripts/reporting/build_4fe4s_readme_figures.py
```
