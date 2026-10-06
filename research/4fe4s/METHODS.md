# 4Fe-4S methods

## Methods ranked by what the pre-run experiments showed (6 October 2026)

| Method | Status | Evidence |
|---|---|---|
| SU(2) DMRG in ER-localized orbitals | **Primary route.** −327.21534 Eh at M = 400 on a laptop; 40 mEh below QAT TrimCI. | [E3](prerun/README.md#e3--dmrg-basis-pilots-su2-s--0-two-zero-noise-sweeps-per-stage) |
| Orbital rotation for DMRG (natural orbitals, split localization, EMO-like) | **Next refinement.** Published EMO-DMRG and TrimCI+COO results show orbital optimization matters at large size. | Literature; P2 in [PLAN.md](PLAN.md) |
| Broken-symmetry UHF | **Diagnostic and initial-state source.** One determinant at −327.0899 Eh; maps the Fe-pair spin basins. | [E2](prerun/README.md) |
| Selected CI from MPS samples | **Planned truth curve (P4).** Measures the space size any sampling method needs. | Mirrors 2Fe-2S Stage A |
| Canonical-orbital selected CI (TrimCI K = 10k) | **Superseded.** 47 mEh above a single broken-symmetry determinant. | [RESULTS.md](RESULTS.md) |
| Canonical-orbital DMRG | **Dropped.** Trapped 390–1,000 mEh above the localized result at equal M. | E3 |
| Ligand-frozen reduced models (CAS(22e,20o), CAS(30e,24o)) | **Not a faithful model.** Freezing 16 or 12 localized ligand orbitals costs 0.81 or 0.37 Eh (converged). Natural-orbital freezes are still 0.61–0.64 Eh higher at M = 400 but unconverged, so their true cost is open. | E5 |
| SQD / sampling-based quantum methods | **Blocked behind G4.** The singlet has no CSF with weight above 0.001 in the best basis, so support is very wide. | E6 |
| Full-space product CI (as 2Fe-2S) | **Not directly transferable.** The existing implementation builds the same-spin matrix over all C(36,27) ≈ 9.4×10⁷ strings. | `scripts/product_space_sci/psci.py` |

## Historical record

- TrimCI K = 10k PT2 estimates provided exploratory scale information.
- A DMRG M = 500 pilot in canonical orbitals was recorded but not promoted.
- Every promoted result still needs a persisted vector or MPS, independent
  replay, residual or truncation evidence, spin diagnostics and resource
  accounting.
