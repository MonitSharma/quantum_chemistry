# 2Fe-2S validation findings

**Date:** 2026-08-29  
**Run:** `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117` on `LHC-104-070`

## Result

The extended PySCF `direct_spin1` run reached its configured 1000-cycle stopping point and reported `-116.60560902656542 Eh`. This is below the public QAT reference `-116.605425 Eh` by approximately `0.184 mEh`.

This value is **not certified as an exact or converged energy**, and the planned Rayleigh–Ritz one-sided bound is **not established** in this audit because the CI vector required for direct validation is unavailable.

## Blocking evidence

- `result.json` reports `converged: false` and `status: unconverged`.
- It reports `ci_checkpoints_written: 0`.
- The referenced checkpoint `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117/scratch/fci_extended/result_ckpt/ci_vector.npy` does not exist.
- Therefore the norm, direct Rayleigh quotient, and direct residual could not be recomputed from the final CI vector.
- The reported `S^2` is `0.00012881776784338724`, multiplicity `1.0002576023562`; this narrowly fails the planned `S^2 < 1e-4` singlet gate.

## Provenance checks

- FCIDUMP SHA-256 in the result: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`.
- Independent HPC hash check: the same SHA-256.
- Header: `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1`.
- The `direct_spin1` calculation is an `MS2=0` calculation and is not automatically a pure singlet.

## DMRG status

The clean `M=2000` DMRG retry preserved its latest completed point, approximately `-116.6055614792 Eh` at sweep 15, with discarded weight approximately `1.17e-5`. It then encountered a Block2 memory-allocation error during the next sweep. This remains useful comparison evidence, not a strict final certification.

## Next action

Do not start quantum sampling or release the reserved node locks. Preserve the logs and partial checkpoints, then rerun a validation-capable FCI job that explicitly writes a usable CI vector, or perform a direct-spin0/singlet-projected cross-check. Only after the vector exists and the spin, norm, Rayleigh quotient, residual, and provenance checks pass may the one-sided bound be reported. Do not label the current scalar result exact or converged.

