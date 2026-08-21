# B9 performance report

## Result

The frozen primary was executed at K10 on the CPU server using execution commit `47adf687ec9657e0e8124701010541d48d9c9567`. The terminal variational energy is **−116.442601571925 Eh**, with residual **1.409115323070065×10⁻¹³**, 10,000 unique determinants, and ordered basis hash `4e081649a6702d6328ea3231e5614c54bb5ad3fd38cd55a72d11e9d60a8a5258`.

The result exactly matches the frozen C5 K10 baseline, so the gain is **0.0 mHa**. This is below the preregistered 10 mHa promotion threshold. The primary is stopped, K25 is **NO-GO**, and K50 is forbidden. No secondary strategy was attempted.

## Compute and provenance

The run used host LHC-104-070, NUMA node 0, physical CPUs 0–17, one selection worker, and `OMP_NUM_THREADS=MKL_NUM_THREADS=OPENBLAS_NUM_THREADS=1`. Wall time was 2,438.5891828592867 s. The canonical FCIDUMP SHA256 is `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; canonical integral NPZ SHA256 is `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`. The result and determinant-manifest hashes are recorded in `B9_K10_RESULT.json`.

Resource ledger: provider calls 0, emulator HQCs 0, physical HQCs 0. HPC archive `~/quantum_chem/qat_b8_b9_20260821.tar.gz` was readback-tested; SHA256 is `0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5`.

## Scientific interpretation

The protected-parent method did not improve the C5 K10 variational result; its terminal selected basis hash is identical to C5 K10. B8’s productive-parent signal is therefore descriptive mechanism evidence, not evidence that this simple protection rule closes the energy gap. The accepted QAT hybrid reference near −116.6046821 Eh remains approximately 162.080528 mHa below the B9 result. This is a negative but reproducible performance result, and it argues against blind K25/K50 scaling of this method.

## Validation and limitations

The final selected-space residual is far below 1e-9, determinant uniqueness and sector identities were checked, and the ordered basis hash matches the baseline. The run’s checkpoint contains the ten iteration histories; iteration energies are pre-append diagnostics, while the terminal result is the final variational diagonalization. There was no independent second production replay because the method returned the exact frozen C5 basis and terminal energy; the exact baseline basis hash supplies the independent identity check.
