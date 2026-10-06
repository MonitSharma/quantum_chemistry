# Fulqrum SQD study for 2Fe–2S

Current direction (2026-10-02): [Helios-1 correlated sampling transfer plan](../../quantum/HELIOS_1_TRANSFER_PLAN.md).
The separate October MPS recovery campaign finished without an accepted
crossing. The completed Fulqrum CPU pilot below validates a backend and
support construction; it does not establish a hardware-ready quantum sampler.

## Scope

This is a new sample-based subspace diagonalization study for the full 2Fe–2S CAS(30e,20o) Hamiltonian. It uses Fulqrum's sparse projected-Hamiltonian builder and eigensolver on sampled determinants. It is separate from earlier active-space embedding work and does not modify or revisit any prior oracle study.

The first run is a CPU-only, zero-HQC method demonstration using an existing canonical-basis sample archive. It is not a hardware result and is not a quantum-advantage claim.

## Inputs and identity

- Hamiltonian: results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
- Hamiltonian SHA-256: bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
- Samples: results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz
- Sample SHA-256: 98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8
- Sample manifest: results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.json
- Sample generator: exact sparse fixed-sector determinant rotation; 10,000 zero-HQC shots, no provider calls, 1,357 unique determinants.
- Sector: 15 alpha and 15 beta electrons, 20 spatial orbitals.
- Matching full-space reference: Phase B Rayleigh value -116.60560912042881 Eh, on the same FCIDUMP hash. The full-space solver did not meet its residual target; this remains a one-sided variational reference, not an exact eigenvalue enclosure.

The raw sample array is already in Fulqrum's documented full-string order: beta orbitals high-to-low, then alpha orbitals high-to-low. A separate 50-determinant projected-matrix audit against the repository Slater–Condon builder matched within 4e-13 Eh. The related public-natural-orbital archives are not used because their Hamiltonian hash and orbital representation differ.

## Fulqrum method

The runner transforms the FCIDUMP integrals to Fulqrum's fermionic operator, applies the extended Jordan–Wigner mapping, builds a full-string subspace from the measured determinant support, and uses SciPy's sparse eigsh interface for the lowest eigenpair. Full-string mode retains each observed alpha–beta determinant pair and avoids an unintended Cartesian-product expansion.

The study measures a nested support curve at up to 100, 250, 500, 1,000, and all unique sampled determinants. It includes the Hartree–Fock determinant as an anchor, verifies its one-determinant energy against PySCF, and records projected energy, residual, sparse-matrix memory, projection/eigensolve time, and process peak RSS.

Fulqrum configuration recovery is not applied in this first run: the selected samples are already exact in particle number and spin projection. A later noisy-sample recovery experiment should be a separately labeled method.

## Environment and reproducibility

- Fulqrum source: /home/hclau/software/fulqrum
- Fulqrum version: 0.4.5
- Fulqrum Git commit: 3a7bfa0be2f3a8d25c569354ef5333e3e24c8d1d
- Isolated Python environment: /home/hclau/venvs/fulqrum_2fe2s
- Results and nohup logs: results/fulqrum_sqd_2fe2s/
- Runner: scripts/fulqrum/run_2fe2s_sqd.py
- Launcher: scripts/fulqrum/launch_2fe2s.sh
- Status checks: scripts/fulqrum/status_2fe2s.sh (paired support) and scripts/fulqrum/status_product_2fe2s.sh (Cartesian product support)

The launcher writes a PID file and log before detaching. It refuses to launch a second copy while the recorded process is running. No existing repository environment or historical result file is changed by the install or study.


## Completed CPU pilot (2026-09-27)

Both support curves completed on the server using Fulqrum 0.4.5 and the hash-verified inputs above.

| Fulqrum subspace | Dimension | Lowest projected energy (Eh) | Gap above matched Phase B Rayleigh value (mEh) | Eigenpair residual (Eh) |
|---|---:|---:|---:|---:|
| Measured full-string pairs | 1,357 | -116.29648986215828 | 309.119258 | 4.21e-9 |
| Independent half-string Cartesian product | 71,514 | -116.37430031626322 | 231.308804 | 1.13e-6 |

The product-space basis lowers the energy by 77.810 mEh relative to the measured-pair basis, because it adds unmeasured alpha-beta combinations. It remains 47.090 mEh above the repository's prior BUDGET-SQD value (-116.4213899080 Eh) and 231.309 mEh above the matched Phase B Rayleigh value. These are materially incomplete energies, not chemical-accuracy results. The Phase B number is itself a one-sided reference with a finite residual.

The product curve's largest Fulqrum CSR representation used about 201 MiB; the process peak was about 2.16 GiB, dominated by the PySCF 15-alpha/15-beta Hartree-Fock convention check. Both projected energies had small measured eigenpair residuals. The product-space endpoint residual is 1.13e-6 Eh. All runs used 12 OpenMP threads, one BLAS thread, and no provider or hardware calls.

Full results are in results/fulqrum_sqd_2fe2s/fulqrum_support_curve.json and results/fulqrum_sqd_2fe2s/fulqrum_product_curve.json. The earlier balanced 261x261 product curve is preserved as results/fulqrum_sqd_2fe2s/fulqrum_product_curve_balanced_261x261.json. Logs and PID files are alongside them.
