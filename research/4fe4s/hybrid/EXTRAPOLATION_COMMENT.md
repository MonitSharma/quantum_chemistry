# Comment: the subspace-dimension extrapolation in arXiv:2611.04496 fails a check against exact 2Fe–2S

**Status: short technical comment, 24 November 2026.** Numbers come from the paper (v1) and from this
project's retained 2Fe–2S results. Inputs and script are in
[`bs_sqd_zenodo/`](bs_sqd_zenodo/README.md) (`results/extrapolation_check.json`, `scripts/extrap_check.py`).

![Extrapolation check](../figures/current/extrapolation_check.png)

## The claim

Kumar et al. fit SQD energies to E(d) = E∞ − A·exp(−κ (ln d)²) and report two agreements:
2Fe–2S, E∞ = −116.606298 ± 0.73 mEh against their DMRG discarded-weight limit −116.606205 ± 0.25 mEh
(0.09 mEh apart); 4Fe–4S, E∞ = −327.244468 ± 1.05 mEh against −327.244797 ± 0.46 mEh (0.33 mEh apart).
The 4Fe–4S agreement is offered as evidence that SQD reaches the near-exact limit.

## Same Hamiltonian, known answer

An explicit orthogonal rotation maps the tracker integrals to Zenodo `fe2s2.fcidump` with a maximum
element difference of 9.9×10⁻¹⁴ Eh in the two-electron tensor. The
full-space ground state on this Hamiltonian is **FCI = −116.60560912 Eh** (project Davidson vector,
residual 9.9×10⁻⁸ Eh, matching the HI-VQE paper's CASCI and QAT issue 239).

## Three internal inconsistencies

| Quantity (paper) | Energy (Eh) | − FCI (mEh) |
|---|---:|---:|
| Deepest SQD point, d = 2.1×10⁸ | −116.603964 | +1.65 |
| Fit evaluated at d = d_max = 2.40×10⁸ (the full space) | −116.604150 | **+1.46** |
| Fit d → ∞ | −116.606298 ± 0.73 | **−0.69** |
| DMRG discarded-weight extrapolation | −116.606205 ± 0.25 | **−0.60 (2.4σ)** |
| Their DMRG at D = 2400 (variational) | −116.605417 | +0.19 |

1. At d = d_max the SQD subspace *is* the full space, so the energy there is FCI. The fitted curve puts it
   1.46 mEh too high at d_max, about 14 % beyond the last computed point.
2. E∞ is the asymptote of a function with no knowledge of d_max. It lies 0.69 mEh **below** FCI, which no
   determinant subspace can reach. On 4Fe–4S the same gap appears: E(d_max) = −327.244111 vs
   E∞ = −327.244468.
3. The DMRG extrapolation also lies below FCI, by 2.4 of its quoted σ. The two estimates agree with each
   other because both overshoot in the same direction, not because both are right.

## The same ansatz on an exact-known ladder

We fitted the identical form, with a 4,000-sample residual bootstrap as in the paper, to this project's
deployable 2Fe–2S Arm A ladder (DMRG M = 500 natural orbitals, spin-complete selected spaces, variational,
replayed; 252 to 7.85 M determinants).

| Fit window | E∞ − FCI (mEh) | quoted σ (mEh) | error / σ | last point − FCI |
|---|---:|---:|---:|---:|
| 129 k – 2.27 M determinants (five selected points, omits 2.06 M) | **−1.29** | 0.16 | −8.2 | +1.26 |
| 258 k – 2.27 M (five largest points) | −0.87 | 0.08 | −10.6 | +1.26 |
| 1.03 M – 7.85 M (five largest points) | −0.09 | 0.03 | −3.4 | +0.24 |
| 16 k – 516 k (6 points) | +2.85 | 1.22 | +2.3 | +6.10 |
| canonical-orbital ladder, trapped 74 mEh above FCI | −159 | 1.3×10⁵ | — | +74.2 |

In the earlier selected window, a fit of three parameters to five points overshot FCI by roughly the
remaining gap (−1.29 mEh from a point +1.26 mEh above), with a bootstrap σ of 0.16 mEh. Using the five
largest checkpoints through that same endpoint reduces the absolute miss to 0.87 mEh and the
bootstrap σ to 0.08 mEh.

## What this means for the 4Fe–4S claim

- The 4Fe–4S fit extrapolates 9.4 mEh beyond its deepest point, from 3.4×10⁻⁶ of the space, with five
  points and two degrees of freedom. On 2Fe–2S, the same protocol extrapolated 2.6 mEh beyond its last point,
  from 0.9 % of the space, and erred by 1.3 mEh.
- Agreement between the SQD and DMRG extrapolations is not evidence of accuracy: on 2Fe–2S both land
  below FCI together.
- The defensible 4Fe–4S statements are the variational ones: SQD −327.235076 at d = 3×10¹⁰; DMRG
  −327.2393952 at D = 4000 (theirs) and −327.2395754 at M = 3000 (ours).

## Caveats

- Our ladder uses Hamiltonian-driven selection, not SQD configuration recovery. Curve shapes differ
  between selection rules, so this test shows that the ansatz is unreliable, not the exact size of the
  error in their 4Fe–4S fit.
- Their 2Fe–2S E∞ lies within 1σ (0.94σ) of FCI, so that number alone is not a significant miss. The
  decisive points are the impossible values at d_max and below FCI, and the 8σ miss under their 4Fe–4S
  protocol on exact data.
- Their 4Fe–4S per-dimension energies for d = 10⁹ and 4×10⁹ are not tabulated in the paper, so their fit
  was not refitted here.

## Suggested fix

Report the variational points as the result. Validate any extrapolation protocol on a system with a
known full-space answer before applying it to 4Fe–4S. Report ⟨S²⟩ for SQD states.
