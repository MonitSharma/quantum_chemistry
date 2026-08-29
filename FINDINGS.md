# 2Fe-2S Validation Findings

**Date:** 2026-08-29  
**Run:** `/home/hclau/quantum_chem/quantinuum-challenge-runs/2fe2s-20260828-225117`  
**Host:** `LHC-104-070`

## Bottom line

The extended PySCF `direct_spin1` calculation reached its configured 1000-cycle limit and reported:

```text
Energy = -116.60560902656542 Eh
```

This is approximately `0.184 mEh` below the public QAT reference of `-116.605425 Eh`.

The result is **not certified as exact or converged**, and the planned one-sided Rayleigh-Ritz bound is **not established** in this audit. The final CI vector required for direct validation was not written, and the reported spin value narrowly misses the planned singlet gate.

## FCI evidence

| Check | Observation | Outcome |
|---|---|---|
| Solver | PySCF `direct_spin1` | `MS2=0` space, not automatically pure singlet |
| Stopping condition | 1000-cycle limit | `converged: false` |
| Reported energy | `-116.60560902656542 Eh` | Below QAT reference |
| Reported `S^2` | `0.00012881776784338724` | Above planned `1e-4` gate |
| Reported multiplicity | `1.0002576023562` | Near singlet, but gate not satisfied |
| CI checkpoints | `0` written | Blocking |
| Referenced vector | `.../scratch/fci_extended/result_ckpt/ci_vector.npy` | Absent |
| Rayleigh quotient | Not independently recomputed | Blocking |
| Residual | Not independently recomputed | Blocking |

The FCI result therefore supports a useful numerical comparison, but not a release-quality eigenvalue certificate.

## Provenance

- FCIDUMP: `2fe_2s_30e_20o.fcidump`
- Header: `NORB=20`, `NELEC=30`, `MS2=0`, `ISYM=1`
- SHA-256 from result: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Independent HPC SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Core energy: `-8.95570250938335 Eh`
- Determinant dimension: `240,374,016`

The Hamiltonian identity check passed.

## DMRG comparison

The clean `M=2000` DMRG retry preserved a latest completed point of approximately `-116.6055614792 Eh` at sweep 15, with discarded weight approximately `1.17e-5`. It then encountered a Block2 memory-allocation error during the next sweep. This is useful independent comparison evidence, but it is not a strict final certification.

## Required next action

1. Preserve the FCI and DMRG logs, scratch data, hashes, and node-lock provenance.
2. Run FCI again with explicit CI-vector checkpoint writing, or use a direct-spin0/singlet-projected cross-check.
3. Recompute spin, norm, density trace, Rayleigh quotient, and residual directly from the vector.
4. Report `E_exact(MS2=0) <= rho` only if those checks pass.
5. Use `nroots=2` and Kato-Temple analysis only if a reliable gap is obtained.

No new 2Fe-2S quantum-sampling run should be started as a record-seeking activity, and the reserved node locks should not be released until the evidence is preserved and verified.

