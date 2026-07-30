# N2 three-geometry local campaign

Manifest: `/home/monitsharma/n2-campaign/N2_THREE_GEOMETRY_CAMPAIGN.json`

All source/output hashes, geometry labels, basis labels, and FCI-presence checks passed.

## Reference energies

| R (A) | Basis | Size | RHF (Ha) | CCSD (Ha) | FCI (Ha) | CCSD status |
|---:|---|---|---:|---:|---:|---|
| 1.1 | canonical_frontier | 16q | -108.953796241 | -109.032154498 | -109.033450062 | converged_reference |
| 1.1 | canonical_frontier | 24q | -108.953796241 | -109.057437825 | -109.059609203 | converged_reference |
| 1.5 | canonical_frontier | 16q | -108.677513841 | -108.885997538 | -108.896489749 | converged_reference |
| 1.5 | canonical_frontier | 24q | -108.677513841 | -108.918719054 | -108.932987714 | converged_reference |
| 3.0 | canonical_frontier | 16q | -108.222373043 | -108.553193975 | -108.749392868 | converged_reference |
| 3.0 | canonical_frontier | 24q | -107.994078775 | -108.629668184 | -108.768664744 | unconverged_diagnostic_only |
| 3.0 | dmrg_natural_frontier | 16q | -108.206875283 | -108.438829359 | -108.782137694 | converged_reference |
| 3.0 | dmrg_natural_frontier | 24q | -108.208942016 | -108.583912826 | -108.799503384 | converged_reference |

## Scientific caveats

- R=3.0 canonical 24q CCSD did not converge after 500 cycles. Its FCI energy is certified, but the CCSD energy is diagnostic only and its amplitudes may be used only as an explicitly uncertified seed.
- The R=3.0 natural-orbital basis derives from a completed retained DMRG MPS that did not satisfy the strict DMRG convergence gate.
- The local bit-flip proxy plus S-CORE can produce a lower error than the noiseless raw sample because stochastic recovery expands the determinant proposal set. This does not mean physical noise improves the prepared quantum state.
- The DMRG-natural R=3.0 active space differs from the canonical frontier active space and is a basis/active-space diagnostic, not another seed for the same Hamiltonian.

Pilot report: `/home/monitsharma/n2-campaign/three_geometry_pilot_16q_v1/THREE_GEOMETRY_PILOT_SUMMARY.md`
