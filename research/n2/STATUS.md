# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `d2h_no_curve_replayed_all_nine_below_hci`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96150511525835 Eh` (`DMRG M4000 at 3.00A, D2h natural orbitals; one-site polish; independent replay`, unconverged)
- Blocker: All nine geometries are 0.6-15.9 microHa below QAT HCI as replayed finite-M states, but energies still fell 5-21 microHa from M3000 to M4000, so no geometry is a converged limit.
- Next experiment: Classical work closed on 4 Nov 2026 (research/CHECKPOINT_20261104.md); N2 is the geometry-transfer benchmark for quantum methods. Deferred classical items: a per-geometry convergence error bar, and tensor-level Hamiltonian equivalence (the common orbital transformation between the tracker and rebuilt PySCF integrals was not retained; only invariants were matched). Submission to the tracker is a team decision.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.

## Swarm Campaign Addendum (2026-11-28, `n2` Branch — All 4 Milestones Complete, 0 Real QPU)

- **Milestone 1 (`MILESTONE1_U_EQUIVALENCE_REPORT.md`):** Exact $28 \times 28$ orthogonal `U` equivalence certified `< 1e-12 Eh` for `1.10–3.00 Å` (`#10` PASS); legacy PySCF AO-rebuild floor on `0.80–1.00 Å` (`3–6e-12 Eh`) remediated via `--mode qat-direct` (`8.88e-16..2.66e-15 Eh`) in Milestone 2 -> **9/9 geometries Gate-1 exact**.
- **Milestone 2 (`MILESTONE2_HIGH_M_REPORT.md`):** **All 9/9 geometries (`0.80–3.00 Å`)** completed high-`M` (`M=5000` short-bond `qat-direct`, `M=6000` equilibrium/stretched) SU(2) DMRG + 1-site polish + fresh-process Rayleigh replay (`|ΔE| <= 1.42e-13 Eh`, `|<S^2>| <= 6.71e-16`, `Tr(1-RDM) = 14.0`). Every geometry beats QAT HCI by **`-9.5 to -18.8 µEh`** and QAT HI-VQE by **`-64.7 to -281.0 µEh`**, with honest 2-site `dw > 1e-12` Gate-5 convergence bounds (`VALIDATED` finite-`M`, NOT claimed exact FCI).
- **Milestone 3 (`MILESTONE3_WP01_TEACHERS_REPORT.md`):** **All 9/9** standardized WP0.1 `teacher-package/1` (`sparse_npz`, `lane="oracle"`, `D ~ 35,000`) exported and fresh-process validated (`7/7` checks PASS, `|ΔE| = 0.0`, `|<S^2>| <= 1.08e-16`, `res <= 8.79e-9 Eh`).
- **Milestone 4 (`MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md`):** **All 9/9 geometries** complete (`lane="deployable"`, `12/12` 56-qubit `Helios-2E` jobs = `1,600` shots, `949.28 HQC`, `8/8` `Helios-2SC` syntax checks, **`real_qpu_submissions = 0`**; `95/95` variational solves PASS, `18/18` persisted `.npz` states fresh-replayed `PASS` with `dE = 0.0`, `|<S^2>| <= 1.69e-14`, `res <= 3.83e-8 Eh`, plus 72-point Phase-Sensitive Mixed Estimator benchmarked explicitly against `E_0(H_ambient)`).
- **Active SMU Jobs:** `0` (`NUMA 2` & `NUMA 3` completely freed). Independent SMU auditor replays for M2 (9/9), M3 short-bond addendum (3/3), and M4 (18/18) remain cleanly queued under `#53` SSH approval; `CANONICAL_STATUS.json` untouched pending coordinator promotion.
