# N₂ dissociation in cc-pVDZ · CAS(14e,28o)

At all **nine bond lengths from 0.80 to 3.00 Å**, the spin-adapted DMRG calculation gives a lower variational energy than both geometry-matched Quantum Advantage Tracker (QAT) submissions. The gain over the stronger comparator, classical heat-bath configuration interaction (HCI), ranges from **9.54 to 18.84 µEh**. Each energy is the expectation value of a retained finite-bond-dimension singlet state. The calculation used classical CPUs and zero quantum shots. [Method and sweep data](n2-benchmark/method.md) · [Independent replay records](n2-benchmark/audit.json)

![N₂ dissociation curve at nine bond lengths, with a second panel resolving energy differences relative to HCI](n2-benchmark/curve.png)

The left panel shows the potential-energy curve. The right panel uses HCI as the zero of energy so the small differences are visible. The two rightmost columns below give **reference energy minus DMRG energy**. Positive values favor DMRG. [Full-precision plot data](n2-benchmark/curve.csv) · [QAT reference energies and original issue links](n2-benchmark/qat_entries.csv)

| Bond length (Å) | Bond dimension M | DMRG energy (Eh) | Below HCI (µEh) | Below HI-VQE (µEh) |
|---:|---:|---:|---:|---:|
| 0.80 | 5000 | −108.6659708433 | 9.54 | 64.74 |
| 0.90 | 5000 | −109.0626141866 | 13.79 | 80.49 |
| 1.00 | 5000 | −109.2323905507 | 14.85 | 134.65 |
| 1.10 | 6000 | −109.2811359973 | 13.80 | 90.90 |
| 1.20 | 6000 | −109.2685851421 | 10.54 | 101.54 |
| 1.50 | 6000 | −109.1285658446 | 18.84 | 145.64 |
| 2.00 | 6000 | −108.9852039094 | 15.21 | 223.51 |
| 2.50 | 6000 | −108.9642137349 | 14.63 | 184.43 |
| **3.00** | **6000** | **−108.9615097473** | **13.55** | **281.05** |

## Tracker entry and scientific scope

QAT groups the N₂ curve under one representative entry, `n2_3-00_14e_28o`. In the original review the maintainers and submitter agreed to use 3.00 Å and to include the other distances as supporting results. At 3.00 Å the accepted HCI and HI-VQE energies are −108.9614962 Eh and −108.9612287 Eh. This branch supplies the full curve for the same 14-electron, 28-spatial-orbital singlet problem at each distance. [Maintainer discussion](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188#issuecomment-4745661893) · [Official Hamiltonians](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/tree/4d27f882d55028162206c4f12b5b6fc6a63868e7/data/variational-problems/hamiltonians/n2_ccpvdz)

The orbital transformation preserves the Hamiltonian. On the SMU server, the research team used separate processes to reload each matrix product state (MPS), evaluate its normalized energy, check the singlet spin and trace the one-particle density matrix to 14 electrons. The largest difference between the auditor and worker replay was 2.84 × 10⁻¹⁴ Eh. This measures reproducibility of the saved states. The remaining error relative to the exact ground state is unknown. [Audit certificate](n2-benchmark/certificate.md) · [Per-geometry convergence and resource records](n2-benchmark/runs)

## Cite the benchmark

If you use the nine-point energy curve, figures, or verification code, please cite the archived benchmark version below. The [citation file](CITATION.cff) provides both authors’ names and the full commit identifier.

> Sharma, M., & Lau, H. C. (2026). *N₂ dissociation in cc-pVDZ: nine-geometry CAS(14e,28o) variational benchmark* (version `04edb40`) [Dataset and verification code]. GitHub. [Benchmark snapshot](https://github.com/MonitSharma/quantum_chemistry/tree/04edb40b461cfbc74e091c91bb49a9267e73225e/n2-benchmark)

## Verify the curve

From the directory containing this README, run the following with Python 3 and NumPy. The check works offline, including from an extracted reviewer archive.

```sh
python -m pip install numpy
python n2-benchmark/verify.py
```

The verifier hashes the QAT integral files, the rotated integral files, the transformation matrices and the individual audit reports. It then transforms all one- and two-electron integrals, checks the recorded energies against both replay records and recomputes the two margins from the 18 original ticket values. A successful run prints nine rows and a final `PASS`. The full-precision evidence for the representative point is in the [3.00 Å run directory](n2-benchmark/runs/R3-00).

### Repeat the wavefunction calculation from a checkpoint

An independent contraction of the energy also requires the retained block2 `KET` checkpoint. The project archived these tensors on SMU. To repeat that check, obtain the matching `scratch/` directory from the authors and place it under the corresponding geometry in `n2-benchmark/runs/`. For 3.00 Å the archived scratch directory occupies about 23 GiB. The replay makes a temporary copy, so allow additional working disk space. On Linux with NumPy, PySCF and block2 installed, run:

```sh
python n2-benchmark/replay_checkpoint.py --run-dir n2-benchmark/runs/R3-00 --qat-fcidump n2-benchmark/runs/R3-00/qat.fcidump --expected-qat-sha256 5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb --threads 8 --stack-gib 16 --output replay-3A.json
```

The shipped audit records were produced with the retained tensors. The packaged replay script resolves input filenames relative to each geometry for use outside SMU. The [worker progress log](n2-benchmark/runs/R3-00/progress.json) records orbital ordering and sweep settings. The [bond-dimension diagnostics](n2-benchmark/runs/R3-00/convergence_bounds_gate5.json) document finite-M behavior.
