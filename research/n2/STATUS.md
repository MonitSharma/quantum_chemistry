# N₂ status

<!-- CANONICAL-STATUS:BEGIN -->
- State: `d2h_no_high_m_9geoms_replayed`
- Hamiltonian: `n2_ccpvdz_geometry_family`
- Certified energy: `null`
- Exploratory energy: `-108.96150974729332 Eh` (`DMRG M6000 at 3.00A, D2h natural orbitals; one-site polish; fresh-process energy replay by the project`, unconverged)
- Blocker: All nine geometries (0.80-3.00 A) have replayed energies 9.5-18.8 microHa below QAT HCI and 64.7-281.0 microHa below QAT HI-VQE with exact tensor-level U equivalence (<= 6.29e-13 Eh), 9/9 WP0.1 teachers, and 9/9 Helios-2E hybrid VGSQD/mixed benchmarks; finite-M DMRG remains an upper bound rather than an exact FCI limit.
- Next experiment: All 4 N2 swarm milestones (M1 9/9 exact U, M2 9/9 M=5000-6000 curve, M3 9/9 WP0.1 teachers, M4 9/9 Helios-2E 56q VGSQD+mixed; 0 real QPU) passed the project checks (results/audits/n2_m2_full_9geoms_CERT.json, n2_m4_part_b2_final_9geoms_CERT.json). Ready for QAT submission decision and publication.
<!-- CANONICAL-STATUS:END -->

## Zero-HQC Follow-up: Equal-HQC Error Detection & High-D Hybrid Singlet (5–6 December 2026)

- **Equal-HQC `[[4,2,2]] × 2` vs. Physical `4q` (`0` new HQC, Dec 2 real `Helios-1` archive):** At matched `638.04 HQC` (`2,400` physical vs. `940` encoded shots/basis), stabilizer-only encoding beats raw physical `4q` (`RMSE 12.42` vs. `21.82 mEh`, `95.2%` win rate, crossover `B* = 50.9 HQC`), while free Z-basis `N = 2` post-selection on physical `4q` (`+9.95 ± 3.17 mEh`, `RMSE 10.46 mEh`) beats stabilizer-only encoding (`+11.66 ± 3.60 mEh`). Adding the matching free logical `N_L = 2` check inside the code space (`95.0%` survival on `Z₀Z₂, Z₀Z₁, Z₄Z₆, Z₄Z₅`) lowers encoded error to **`+6.56 ± 3.21 mEh`** (**`RMSE = 7.69 mEh`** at `638.04 HQC`), beating `N = 2`-post-selected physical `4q` in **`75.4%`** of subsamples past **`B* = 196.4 HQC`**. [Equal-HQC analysis](../../results/helios1_pathways_n2_followup/n2_equal_hqc_analysis.json) · [Script](../../scripts/hardware/analyze_n2_equal_hqc.py)
- **High-`D` Deployable `D₂h-A_g` Spin-Complete Hybrid Singlet (`0` new HQC, SMU NUMA 1):** Scaling archived 56q `Helios-2E` VGSQD seeds and matched classical HF controls to `D = 2.5M` via grid-free sparse CSR (`18.38 GiB` peak RSS, `⟨S²⟩ ≤ 1.44×10⁻¹⁶`, `res ≤ 1.86×10⁻⁸ Eh`) across all 4 anchors cuts the Milestone 4 gap to QAT HI-VQE by `33×–49×`: `1.10 Å` **`-109.28086392 Eh`** (`+181.2 µEh`), `1.50 Å` **`-109.12809442 Eh`** (`+325.8 µEh`), `2.00 Å` **`-108.98430067 Eh`** (`+679.7 µEh`), and `3.00 Å` **`-108.96065702 Eh`** (`+571.7 µEh`). VGSQD gives a `+1.3` to `+81.0 mEh` head start at `D = 250k` and converges to near-parity with matched classical EN-PT2 by `D = 2.5M` (`X_Q = -0.26 to +12.44 µEh`). [Summary](../../results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_summary.json) · [Script](../../scripts/n2_swarm/run_n2_high_d_hybrid.py)

## Stretched N₂ on Helios-1 · 2 December 2026

At 2.00 Å the shallow circuit gave a direct energy of −108.578825 ± 0.002460 Eh. Reconstructing a state from those measurements gave −108.582589 Eh, 0.78 mEh above the exact answer for this four-orbital model. The shot-resampling range for that error was 0.31–1.76 mEh. It spans the 1.6 mEh chemical-accuracy target. The nine-geometry benchmark above uses the larger 28-orbital model. [Direct measurements](../../results/helios1_pathways_n2_followup/n2_hw_analysis.json) · [Reconstruction](../../results/helios1_pathways_n2_followup/n2_hw_reconstruction.json)

In the deeper circuits, error detection reduced the estimated energy error by 9.74 ± 5.23 mEh (one standard error). Encoding used 1,605.72 HQC and the ordinary circuit used 638.04 HQC. The difference is about 1.9 standard errors at unequal cost. The immediate question is which circuit gives the smaller energy error at the same spend. The archived shots support that analysis at zero additional HQC. A second bond length would then test whether the result repeats. [Measurements](../../results/helios1_pathways_n2_followup/n2_hw_analysis.json) · [Receipts](../../results/helios1_pathways_n2_followup/n2_receipts.json) · [Quantum roadmap](../QUANTUM_TRACKS_ROADMAP.md#where-to-use-helios-1-next)

The geometry-specific FCIDUMP SHA-256 values live in `CANONICAL_STATUS.json`; the 3.00 Å tracker result is not the only N₂ geometry in scope.

## Swarm Campaign Closeout (2026-11-28 — All 4 Milestones Project-Verified & Merged, 0 Real QPU)

- **Milestone 1 (`MILESTONE1_U_EQUIVALENCE_REPORT.md`):** Exact $28 \times 28$ orthogonal `U` equivalence certified `< 1e-12 Eh` for `1.10–3.00 Å` (`#10` PASS); legacy PySCF AO-rebuild floor on `0.80–1.00 Å` (`3–6e-12 Eh`) remediated via `--mode qat-direct` (`8.88e-16..2.66e-15 Eh`) -> **9/9 geometries Gate-1 exact**.
- **Milestone 2 (`MILESTONE2_HIGH_M_REPORT.md`, cert `results/audits/n2_m2_full_9geoms_CERT.md`):** **All 9/9 geometries (`0.80–3.00 Å`)** verified by the project (`M=5000` short-bond `qat-direct`, `M=6000` equilibrium/stretched; `max|ΔE| = 2.84e-14 Eh`, `max|<S²>| = 6.71e-16`, `Tr(1-RDM) = 14.0`). Every geometry beats QAT HCI by **`-9.5 to -18.8 µEh`** and QAT HI-VQE by **`-64.7 to -281.0 µEh`**.
- **Milestone 3 (`MILESTONE3_WP01_TEACHERS_REPORT.md`, certs `n2_m3_wp01_teachers_6geoms_CERT.md` & `n2_m3_addendum_3geoms_CERT.md`):** **All 9/9** standardized WP0.1 `teacher-package/1` (`sparse_npz`, `lane="oracle"`, `D ~ 35,000`) verified by the project (`7/7` checks PASS, `max|ΔE| = 8.53e-14 Eh`, `|<S²>| <= 1.08e-16`).
- **Milestone 4 (`MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md`, certs `n2_m4_part_a_helios2e_vgsqd_CERT.md` & `n2_m4_part_b2_final_9geoms_CERT.md`):** **All 9/9 geometries** verified by the project (`lane="deployable"`, `12/12` 56-qubit `Helios-2E` jobs = `1,600` shots, `949.28 HQC`, **`real_qpu_submissions = 0`**; `18/18` persisted `.npz` states independently replayed `PASS`, plus 72-point Phase-Sensitive Mixed Estimator).
- **Status:** Merged into `main` and promoted in `CANONICAL_STATUS.json` (`0` active SMU N₂ jobs).
