# 4Fe–4S: a classical reference before quantum advantage

This branch studies the mixed-valence iron–sulfur cubane model
\([\mathrm{Fe}_4\mathrm{S}_4(\mathrm{SCH}_3)_4]^{2-}\) in the
CAS(54e,36o) active space. Its challenge is more than the size of the
determinant space: 54 electrons occupy 36 strongly correlated orbitals, with
many open shells and competing spin couplings.

The immediate goal is a reproducible, scalable classical reference. Quantum
and hybrid calculations become meaningful comparisons only after the
Hamiltonian, spin state, variational status, and retained wavefunction are
matched and documented.

## Benchmark definition

| Property | Definition |
|---|---|
| Active space | CAS(54 electrons, 36 spatial orbitals) |
| Fixed-spin sector | \(N_\alpha=N_\beta=27\), \(M_S=0\) |
| Determinant dimension | \(\binom{36}{27}^2=8{,}862{,}957{,}169{,}158{,}400\) |
| Hamiltonian identifier | `4fe_4s_54e_36o` |
| FCIDUMP SHA-256 | `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af` |

The fixed \(M_S=0\) sector contains states of several total spins. Equal alpha
and beta populations do not prove \(S=0\); a singlet claim needs a spin-adapted
state or an explicit \(\langle S^2\rangle\) check. The target and spin
diagnostics are therefore kept separate in this project.

## Where the project stands

The strongest project result is a **strictly replayed variational energy in a
fixed 10,000-determinant subspace**:

\[
E_{K=10{,}000}=-327.0427023211641\;E_h,
\qquad \|r\|=5.03\times10^{-13}.
\]

This certifies the selected-space Rayleigh result, not the full CAS. The
associated EN-PT2 estimate, \(-327.0724849889\;E_h\), is nonvariational and
is not a certificate. The project has no full-CAS certification and remains
on a **classical-first hold** pending a larger, scalable selected-CI or
converged DMRG baseline.

The accepted QAT TrimCI reference is \(-327.175\;E_h\) at about
\(6.2\times10^7\) determinants. A QAT SQD result is \(-326.913\;E_h\).
Newer literature reports substantially lower finite-DMRG and selected-CI
energies, but those calculations use different orbital and spin-isomer
choices. Their integral files and energy conventions have not been compared
integral-by-integral with this branch's pinned FCIDUMP, so they are useful
context rather than certified same-Hamiltonian targets.

### Reported energy landscape

![Reported 4Fe–4S CAS(54e,36o) energies, relative to the accepted QAT TrimCI value. Literature calculations are contextual comparisons; Hamiltonian and spin-basin identity have not been audited against this branch.](research/4fe4s/figures/readme_energy_landscape.svg)

The plot separates finite variational values from extrapolations and the
project's nonvariational PT2 estimate. More negative energy is lower, but
cross-study ordering alone does not identify a common electronic state.

### Selected-CI convergence in the COO literature

![Fourteen reported TrimCI plus core-optimized-orbital variational points for the 4Fe–4S BS1 state, with the paper's extrapolation shown separately.](research/4fe4s/figures/readme_coo_convergence.svg)

The 2026 TrimCI+COO preprint reports a largest finite variational point of
\(-327.242156\;E_h\) at \(5.12\times10^9\) determinants and an extrapolation
of \(-327.2441\;E_h\). Its `COO` means **Core-Optimized Orbitals**; the
project's historical `full-COO` path label is not a claim that this orbital
optimization method was used.

## Reference ladder and caveats

| Result | Energy (\(E_h\)) | Evidence class |
|---|---:|---|
| QAT SQD | −326.913 | Accepted QAT comparison point; projected, variational status not established |
| Project TrimCI, K=10,000 | **−327.042702321** | Strict replay; variational within the selected space |
| Project EN-PT2, K=10,000 | −327.072484989 | Nonvariational diagnostic |
| QAT TrimCI, ~6.2×10⁷ determinants | −327.175 | Accepted external classical reference |
| Li–Chan DMRG, D=4,000 | −327.2396369 | Finite-D; source describes it as unconverged |
| TrimCI+COO, 5.12×10⁹ determinants, BS1 | −327.242156 | Finite selected-CI variational value; literature context |
| GPU SU(2)-DMRG, D=12,288 | −327.24466 | Finite-D variational value; literature context |
| EMO-DMRG, D=20,000, BS3 | −327.247036 | Finite-D variational value; strongest finite literature value identified in the reviewed sources |
| TrimCI+COO BS1 extrapolation | −327.2441 | Extrapolated; not variational |
| SU(2)-DMRG extrapolations | −327.2471 / −327.2469 | Extrapolated; not variational |
| EMO-DMRG BS3 extrapolation | −327.248858 | Extrapolated; not variational |

“Strongest finite literature value” is a scoped literature search, not a
project-certified reference. The reviewed papers report several spin basins
(BS1–BS3), orbital bases, and extrapolation protocols. A direct comparison
requires matching the full one- and two-electron integrals, core-energy
convention, and electronic state. In particular, the TrimCI+COO points are
reported for BS1, while the lowest finite EMO-DMRG value above is BS3.

## Why this benchmark is difficult

- Many open-shell orbitals create strong multireference character.
- Several spin couplings and near-degenerate basins complicate state identity.
- The \(M_S=0\) determinant sector is enormous, and is not itself a pure-spin
  sector.
- A reproducible selected-CI or DMRG comparison should report orbital basis,
  selection or bond dimension, retained vectors, and convergence checks.
- Extrapolated energies can be useful estimates, but are not variational upper
  bounds and should be presented apart from finite calculations.

These features echo the original Fe–S literature, which found dense
low-lying states and important metal-centered \(d\rightarrow d\) excitations
that simple spin-only models can miss.

## Research direction

The current gate is classical: grow beyond the 10k selected space with a
scalable representation, retain the vector, replay the energy independently,
and report residual and resource use. In parallel, establish spin identity
and integral-level provenance for public literature values. Only then should
quantum sampling or SQD be compared against a matched classical baseline.

Phaseless AFQMC is a relevant later route: recent work on mixed-valence
4Fe–4S finds that trial-state chemistry and spin symmetry matter more than
the lowest UHF energy alone, and reports rapid trial-overlap decay that can
bias stochastic energies downward. Any future AFQMC result here should track
trial overlap and bias checks alongside energy.

The 4Fe–4S evidence, methods, and status are collected in
[`research/4fe4s/`](research/4fe4s/). Portfolio results remain in the
[generated headline table](#current-headline-results); reproduction guidance
is in [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md).

## Current headline results

<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->
| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |
|---|---:|---:|---:|---|
| 2Fe-2S | -116.605608991228 | -116.605425000000 | -0.183991 | CERTIFIED |
| N2 3.00 A | -108.961456867634 | -108.961496200000 | 0.039332 | EXPLORATORY |
| 4Fe-4S | -327.042702321164 | -327.175000000000 | 132.297679 | VALIDATED |
<!-- GENERATED:HEADLINE_RESULTS:END -->

The generated label describes the project record's selected-space validation;
it does not mean that the full CAS is certified. Canonical values are read
from [`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json).

## Sources

- [Sharma et al., *Nature Chemistry* (2014), low-energy spectrum of iron–sulfur clusters](https://doi.org/10.1038/nchem.2041)
- [Li & Chan, *J. Chem. Theory Comput.* (2017), spin-projected MPS and Fe–S model data](https://doi.org/10.1021/acs.jctc.7b00270)
- [QAT TrimCI result, issue #58](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker/issues/58) · [QAT SQD result, issue #8](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker/issues/8)
- [Zhai et al., arXiv:2601.04621, 4Fe–4S DMRG and spin-isomer results](https://arxiv.org/abs/2601.04621)
- [Legeza et al., arXiv:2603.28648, GPU SU(2)-DMRG benchmark](https://arxiv.org/abs/2603.28648)
- [Zhang & Otten, arXiv:2605.22977, TrimCI with Core-Optimized Orbitals](https://arxiv.org/abs/2605.22977)
- [Danilov et al., arXiv:2605.03981, ph-AFQMC trial-state accuracy and limitations for iron–sulfur clusters](https://arxiv.org/abs/2605.03981)

## Repository map

- [4Fe–4S research notes and methods](research/4fe4s/)
- [Canonical result state](results/project_state/CANONICAL_STATUS.json)
- [Hamiltonian manifest](results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json)
- [Strict selected-space certificate](docs/full_trimci_coo/STRICT_SELECTED_SPACE_CERTIFICATION.md)
- [Reproduction instructions](REPRODUCIBILITY.md)
