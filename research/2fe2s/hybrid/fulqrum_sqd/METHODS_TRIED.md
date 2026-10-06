# 2Fe–2S methods tried and Fulqrum SQD record

Update 2026-10-02: the separate [MPS sampling/recovery closeout](../../../../results/2fe2s_zero_hqc_gate_20261002/README.md)
passed occupation validation but produced no accepted crossing. The current
design is the [Helios-1 transfer plan](../../quantum/HELIOS_1_TRANSFER_PLAN.md).
The completed CPU pilot and decoder corrections below remain historical
evidence; they do not establish hardware readiness.

This ledger records the established method comparisons that motivate the new Fulqrum run, then adds the Fulqrum methods as they are actually executed. It does not replace the canonical program status or its detailed historical reports.

## Existing matched 2Fe–2S methods

| Method | Recorded result | Interpretation |
|---|---:|---|
| Full-CAS direct-spin-1 Davidson, Phase A | -116.60560912042631 Eh | Hash-linked starting vector for the canonical FCIDUMP below. |
| Full-CAS direct-spin-1 Davidson, Phase B | -116.60560912042881 Eh; residual 9.8649e-8 Eh | Best independently rechecked Rayleigh value on the same Hamiltonian; solver stopped before its requested residual target. |
| Block2 DMRG, M=4000 | -116.6056065133 Eh | Ten sweeps and two stable cycles; terminal MPS was not independently replayed. |
| Orbital-optimized selected CI | -116.5789050364 Eh | Converged selected space of 53,158 determinants. |
| Dice/SHCI | -116.5277641310 Eh | 1,573,366 determinants; memory-limited. |
| BUDGET-SQD recovery | -116.4213899080 Eh | K=25,000; prior sample support/recovery baseline. |
| External HI-VQE reference | -116.6046821 Eh | External comparison point, not a result from this server. |

These values and their qualifications are summarized in research/2fe2s/README.md and research/2fe2s/METHODS.md. They must only be compared when their Hamiltonian identities and orbital bases match. The Fulqrum input hash is bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7, the same hash documented for the Phase B continuation.

## Fulqrum methods in this study

| Method | Status | Description |
|---|---|---|
| Fulqrum direct sampled-subspace SQD, first decoder | Superseded; invalid data interpretation | The initial loader reversed the raw orbital order. Its symmetric Hartree–Fock-only convention check passed, but it did not validate sampled configurations. Output is preserved as initial_invalid_reversed_orbital_order.json and is excluded from scientific results. |
| Fulqrum projected-matrix convention audit | Passed | A 50-determinant matrix in beta-then-alpha full-string order agrees with the independent Slater–Condon matrix to 3.98e-13 Eh maximum absolute element difference. |
| Fulqrum direct sampled-subspace SQD, corrected decoder | Completed | Full-string support from the canonical 10,000-shot exact sparse fixed-sector archive; Hartree–Fock anchor; nested supports up to all 1,357 unique measured determinants. Energy -116.29648986215828 Eh; residual 4.21e-9 Eh. |
| Fulqrum iterative configuration recovery | Not run | Deferred because the selected samples already satisfy the target 15-alpha/15-beta sector. It should be assessed separately on explicitly noisy samples. |
| Fulqrum half-string Cartesian-product subspace | Completed | Independent empirical-frequency rankings of alpha and beta half strings; all 274 alpha by 261 beta strings, 71,514 determinants. Energy -116.37430031626322 Eh; residual 1.13e-6 Eh. |

## Required interpretation

Fulqrum diagonalizes the specified Hamiltonian inside the supplied determinant span. Its energy is variational for that span, but it cannot add information missing from the sampled support. The present sample source is a classical exact sparse simulator, with zero provider and hardware calls. Any result is therefore a classical SQD backend benchmark. It is not a quantum-hardware result, nor evidence of quantum advantage.

## Completed Fulqrum pilot outcome (2026-09-27)

Both runs used Fulqrum 0.4.5 on CPU, the same hash-verified FCIDUMP and existing canonical 10,000-shot sample file. The samples came from a classical exact sparse fixed-sector simulator (0 provider calls, 0 hardware calls).

| Support | Dimension | Energy (Eh) | Above matched Phase B Rayleigh (mEh) | Residual (Eh) |
|---|---:|---:|---:|---:|
| Exact observed alpha-beta pairs | 1,357 | -116.29648986215828 | 309.119258 | 4.21e-9 |
| Cartesian product of all observed alpha and beta strings | 71,514 | -116.37430031626322 | 231.308804 | 1.13e-6 |

The product basis improves the measured-pair result by 77.810 mEh, but this mainly reflects adding pairings absent from the observed full strings. Its result remains 47.090 mEh above the prior BUDGET-SQD value (-116.4213899080 Eh) and 231.309 mEh above the matched Phase B Rayleigh value. Treat this as a classical SQD backend demonstration, not a solution to the 2Fe–2S accuracy problem or a hardware/advantage result.

The product run used all 274 alpha and 261 beta strings. The earlier balanced 261x261 run (68,121 determinants) was preserved separately. Maximum product CSR memory was 210,527,428 bytes (~200.7 MiB); process peak RSS was ~2.16 GiB, mostly from the PySCF convention check. All output data and append-only nohup logs remain under results/fulqrum_sqd_2fe2s/. The initial reversed-order attempt remains preserved and explicitly excluded.

For the next scientifically informative step, use genuinely noisy samples from a measured or noise-model source and evaluate Fulqrum configuration recovery, then compare recovered support/energy with the exact classical-sample baseline under the same Hamiltonian hash. Do not interpret the current result as quantum hardware output.
