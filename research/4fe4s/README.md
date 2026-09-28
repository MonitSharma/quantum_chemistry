# 4Fe–4S · CAS(54e,36o)

The 4Fe–4S cubane is a mixed-valence iron–sulfur model with a large,
strongly correlated active space. The research priority on this branch is to
establish a scalable classical baseline before judging quantum or hybrid
results.

## Model and sector

| Quantity | Value |
|---|---|
| Active space | CAS(54 electrons, 36 spatial orbitals) |
| Spin populations | `Nα = Nβ = 27`, hence `MS = 0` |
| Fixed-`MS` determinant count | `C(36,27)^2 = 8,862,957,169,158,400` |
| Hamiltonian ID | `4fe_4s_54e_36o` |
| FCIDUMP SHA-256 | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

Equal alpha and beta populations specify `MS = 0`, not total spin `S = 0`.
The desired singlet state must be checked with a spin-adapted method or an
explicit spin diagnostic such as `⟨S²⟩`. The determinant count above is for the
fixed-population sector and includes multiple total-spin sectors.

## Current project result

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

## Energy context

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

## Scientific context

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

Build a larger selected-CI or converged DMRG baseline with a scalable
representation, retained state vector, independent replay, residual, spin
diagnostics, and resource accounting. Audit candidate literature Hamiltonians
integral-by-integral, including the core-energy convention, before treating
their energies as direct references. Quantum work remains downstream of
those gates.

## Evidence and related documents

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
