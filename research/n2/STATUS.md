# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `d2h_no_high_m_9geoms_replayed`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96150974729332 Eh` (`DMRG M6000 at 3.00A, D2h natural orbitals; one-site polish; fresh-process energy replay by the project`, unconverged)
- Blocker: All nine geometries (0.80-3.00 A) have replayed energies 9.5-18.8 microHa below QAT HCI and 64.7-281.0 microHa below QAT HI-VQE with exact tensor-level U equivalence (<= 6.29e-13 Eh), 9/9 WP0.1 teachers, and 9/9 Helios-2E hybrid VGSQD/mixed benchmarks; finite-M DMRG remains an upper bound rather than an exact FCI limit.
- Next experiment: All 4 N2 swarm milestones (M1 9/9 exact U, M2 9/9 M=5000-6000 curve, M3 9/9 WP0.1 teachers, M4 9/9 Helios-2E 56q VGSQD+mixed; 0 real QPU) passed the project checks (results/audits/n2_m2_full_9geoms_CERT.json, n2_m4_part_b2_final_9geoms_CERT.json). Ready for QAT submission decision and publication.
<!-- CANONICAL-STATUS:END -->

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.

## Swarm Campaign Closeout (2026-11-28 — All 4 Milestones Project-Verified & Merged, 0 Real QPU)

- **Milestone 1 (`MILESTONE1_U_EQUIVALENCE_REPORT.md`):** Exact $28 \times 28$ orthogonal `U` equivalence certified `< 1e-12 Eh` for `1.10–3.00 Å` (`#10` PASS); legacy PySCF AO-rebuild floor on `0.80–1.00 Å` (`3–6e-12 Eh`) remediated via `--mode qat-direct` (`8.88e-16..2.66e-15 Eh`) -> **9/9 geometries Gate-1 exact**.
- **Milestone 2 (`MILESTONE2_HIGH_M_REPORT.md`, cert `results/audits/n2_m2_full_9geoms_CERT.md`):** **All 9/9 geometries (`0.80–3.00 Å`)** verified by the project (`M=5000` short-bond `qat-direct`, `M=6000` equilibrium/stretched; `max|ΔE| = 2.84e-14 Eh`, `max|<S²>| = 6.71e-16`, `Tr(1-RDM) = 14.0`). Every geometry beats QAT HCI by **`-9.5 to -18.8 µEh`** and QAT HI-VQE by **`-64.7 to -281.0 µEh`**.
- **Milestone 3 (`MILESTONE3_WP01_TEACHERS_REPORT.md`, certs `n2_m3_wp01_teachers_6geoms_CERT.md` & `n2_m3_addendum_3geoms_CERT.md`):** **All 9/9** standardized WP0.1 `teacher-package/1` (`sparse_npz`, `lane="oracle"`, `D ~ 35,000`) verified by the project (`7/7` checks PASS, `max|ΔE| = 8.53e-14 Eh`, `|<S²>| <= 1.08e-16`).
- **Milestone 4 (`MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md`, certs `n2_m4_part_a_helios2e_vgsqd_CERT.md` & `n2_m4_part_b2_final_9geoms_CERT.md`):** **All 9/9 geometries** verified by the project (`lane="deployable"`, `12/12` 56-qubit `Helios-2E` jobs = `1,600` shots, `949.28 HQC`, **`real_qpu_submissions = 0`**; `18/18` persisted `.npz` states independently replayed `PASS`, plus 72-point Phase-Sensitive Mixed Estimator).
- **Status:** Merged into `main` and promoted in `CANONICAL_STATUS.json` (`0` active SMU N₂ jobs).
