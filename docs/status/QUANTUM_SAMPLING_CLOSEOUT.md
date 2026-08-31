# Quantum Sampling Closeout — 2Fe–2S

**Status:** `CLOSED_NEGATIVE`
**Disposition:** `LOCAL_SAMPLER_WEAK`
**Last updated:** 2026-08-29

Roughly thirty distinct quantum sampler architectures were screened against the 2Fe–2S
benchmark. **All were support-short or energetically weak.** This document is the closeout
record. It is a genuine scientific result and is intended to be citable as such.

---

## Summary

| Metric | Value |
|---|---:|
| Sampler families screened | ~30 |
| Families that opened the local gate | **0** |
| Local gate | −116.58 Eh |
| Strongest verified canonical recovery | −116.42884505016 Eh (K=50,000) |
| Distance from local gate | **151.155 mHa** |
| Distance from QAT reference | **176.58 mHa** |
| Lifetime hardware spend | 113.77 HQC (all H2-1) |
| New HQC in current campaign | **0** |

For calibration: classical Dice SHCI reached **1,573,366 determinants** and was still
**77.7 mHa** above the QAT reference. No quantum sampler came close to that.

---

## Recovery-axis endpoints

| Method | K | Energy (Eh) | vs QAT ref | Residual | Status |
|---|---:|---:|---:|---:|---|
| G8/D32 canonical EN recovery | 50,000 | −116.42884505016 | +176.58 mHa | 2.164e-13 | **strongest verified** |
| G8/D32 canonical | 25,000 | −116.42138990800 | +184.04 mHa | — | reproducible baseline |
| Hamiltonian walk (non-canonical archive) | 100,000 | −116.45887534480 | +146.55 mHa | 3.069e-13 | diagnostic only |
| Hamiltonian walk | 50,000 | −116.42770592020 | +177.72 mHa | 2.413e-13 | diagnostic |
| Core-1000 incremental | 15,000 | −116.41699031674 | +188.43 mHa | 5.189e-13 | — |
| ASCI recovery | 25,000 | −116.42121935181 | +184.21 mHa | — | — |
| Ext-SQD natural-basis | 2,099 | −116.31546282792 | +289.96 mHa | — | — |
| HCI matched recovery | 5,000 | −116.39654435482 | +208.88 mHa | — | weaker than ASCI |

---

## Sampler families screened — all negative

| Family | Best unique dets | Best energy (Eh) | Outcome |
|---|---:|---:|---|
| Canonical LUCJ J8/L2 scale=4 | 99 | — | K=100/500 support-short |
| G–J–G exploratory baseline | 575 | −116.29087658956 (K=500) | support-short |
| G–J–G J16/L1 scale-4 | 539 | −116.29419553939 (K=500) | support-short |
| Heterogeneous G–J–G (8-pair scale-2) | 704–805 | −116.22523634816 (K=500) | support-short |
| Held-out training-graph G–J–G | 643 | −116.11234298462 (K=500) | support-short |
| Deterministic Hamiltonian excitation walk | 563 | −116.40469077438 (K=500) | best walk; still short |
| Randomized Trotter/jitter walk | — | −116.37564063231 (K=500) | weaker |
| Dice complete transition graph | 853–896 | ~−116.207912 (K=500) | zero held-out hits |
| Dice high-angle path (corrected) | 564 | — | K=500 support-short |
| Dice larger-angle path scale 0.15 | 377 | — | 1 held-out hit; short |
| Uniform random-angle control | 440 | −116.20892285754 (K=100) | control; short |
| Shot-level randomized double ensemble | 358 | −116.15760443873 (K=100) | negative ablation |
| Spin-adapted double group | 320 | −116.13124304493 (K=100) | support-short |
| Adaptive Jastrow (covariance-driven) | 366 | −116.24000610082 (K=100) | support-short |
| Density-assisted opposite-spin hopping | 430 | — | K=500 support-short |
| Multireference seeded ensemble | 157 | −116.17292645983 (K=100) | support-short |
| Interleaved Givens/double schedule | 120 | −116.26045271303 (K=100) | support-short |
| Three-body Jastrow | 84 | — | support-short |
| Coefficient-weighted CSF transition | — | −116.21111681255 (K=100) | support-short |
| Partial-MPS 1-RDM natural orbital | — | −116.08140072686 (K=500) | support-short |
| Target-graph J=0.30 / J=1.00 | — | −116.08317410533 / −116.02993109268 | very weak |
| Hamiltonian-ranked sparse doubles | — | −116.04562150919 (K=500) | very weak |
| Low-rank factorized pair (rank-1/2 SVD) | 38–47 | — | support-short |
| Rank-4 double-pair-transfer | 48 | — | support-short |
| Canonical rank-3 sparse sampler | 18 | — | support-short |
| Eight-generator JW mixed-spin double | 14–19 | — | support-short |
| Natural-basis LUCJ | 9–12 | — | support-short |
| Sector-preserving spin exchange (8) | 1–2 | — | support-short |
| Spin exchange (16/32) | — | — | exceeded 2M-state bound |
| Full G1=38 generation-2 scaffold | — | — | 2,125,290 states vs 2M bound |
| MP2-initialized LUCJ / fixed-Givens | — | — | support-short |
| Dense cross-spin LUCJ | 51 | — | support-short / runtime bound |
| One-layer G–J–G, 20 onsite edges | 575 | −116.29087658956 (K=500) | negative ablation |

### Runtime-bounded (no result returned)

| Attempt | Bound hit |
|---|---|
| 32-generator Pauli double screen | 900 s |
| Covariance-graph G–J–G MPS screen | 900 s |
| Dense 20-edge cross-spin geometry | 300 s |
| 20,000-shot LUCJ replay | >20 min, no archive |
| Core-2000 recovery at K=10,000 | 30 min |
| Larger measured-support recovery | 276 s, CPU-bound |

---

## Negative ablations worth recording

| Ablation | Finding |
|---|---|
| Anchor diversification | frequency top-99 (−116.39617096127) beat rank/spin round-robin (−116.39604327161) and farthest-point (−116.39588703996). Diversifying the anchor did **not** help. |
| Ensemble pooling | combining covariance + held-out guided archives reached −116.37919522805 at K=2,500 — **weaker** than the single stratum. Pooling the same streams does not help. |
| More raw measured support | recovery from all 1,709 measured determinants reached −116.37245741216, **worse** than the 99-determinant anchor. More support ≠ better. |
| Recovery ordering | original frequency ordering best at −116.30948786955; excitation-rank and spin-sector round-robin were weaker. Ordering is not the missing ingredient. |
| Angle optimization against exact K=100 proxy | improved the proxy by 8.176 mHa but **reduced** 5,000-shot support from 95 to 44 unique determinants, zero held-out hits. Negative downstream utility. |
| Increasing shots | 2,000-shot continuation reached −116.35861771084, no improvement over 1,000 shots. |

---

## Reference diagnostics (classical, never appended to a quantum proposal)

| Reference | Energy (Eh) |
|---|---:|
| Public guided Davidson top-512 support, projected | −116.37046267585 |
| Public natural top-512 support, projected | −116.48626027880 |
| Best 10,000-shot archive overlap with guided support | 163 determinants, 0.9216 coefficient weight |

---

## Bit-convention audit

Dice CSV strings written by `format(mask, '020b')` are standard big-endian binary text and
must be decoded with `int(bits, 2)`. The previous character-reversal reader was **wrong**.

- Correction limited to Dice CSV readers; public Davidson and natural-orbital readers
  unaffected.
- Pre-audit artifacts retained as historical diagnostics.
- Corrected v2 screens and hashes: `results/qat_phase_b5_2fe2s/validation/dice_bit_convention_audit.json`
- Post-correction result: 564 unique determinants, still K=500 support-short; measured-only
  K=5,000 recovery reached −116.41886630100, weaker than the canonical K=50,000 baseline.

---

## Physical hardware — closed

### Quantinuum H2-1 (113.77 HQC total)

| Stage | Shots | HQC | Result |
|---|---:|---:|---|
| Smoke | 10 | 7.98 | 7/10 sector-valid |
| HF control | 100 | 13.60 | 90% sector validity, exact-HF recovery |
| v2 discovery | 25 | 12.47 | positive r=5 utility, 5 novel supports |
| v2 discovery extension | 50 | 19.93 | positive r=5 utility, 6 novel supports |
| v3 confirm-01 | 50 | 19.93 | 33/50 valid, 9 novel, excess −0.00151076 Eh |
| v3 confirm-02 | 50 | 19.93 | 35/50 valid, 7 novel, excess −0.00143573 Eh |
| v3 confirm-03 | 50 | 19.93 | 39/50 valid, 8 novel, excess **+0.00870818 Eh** |

Across v3: support feasibility 3/3, positive GQ 3/3, **registered-classical wins 1/3**.
Final outcome `R5_PHYSICAL_UTILITY_WITH_MIXED_CLASSICAL_EXCESS`. The primary `r=10` endpoint
was support-short in both v2 jobs. No fourth job authorized.

### IBM `ibm_marrakesh` topology study

| System | Native depth | Heavy-hex depth | Overhead | Post-selection | S-CORE |
|---|---:|---:|---:|---|---|
| 2Fe–2S (40q) | 453 | 3,104 | 6.8× | **0 valid shots** | 3,990,709 mHa error |
| N2 (56q) | 506 | 2,839 | 5.6× | 100% faulted | 727.134 mHa error |

The 2Fe–2S circuit thermalized completely. ZNE fallback failed with
`RuntimeJobMaxTimeoutError`.

See [`docs/HARDWARE_COMPARISON_RESULTS.md`](../HARDWARE_COMPARISON_RESULTS.md).

---

## Conclusion

The support deficit is **fundamental, not parametric**. Increasing shots, increasing angles,
reordering layers, diversifying anchors, pooling streams, and optimizing against exact proxies
all failed to open the local gate. Further work must change the correlation graph or the
sampler family — not the parameters.

Combined with the finding that 2Fe–2S CAS(30e,20o) is **exactly solvable by conventional
FCI** (240,374,016 determinants, 1.92 GB per CI vector), there is no remaining headroom for
quantum sampling to demonstrate advantage on this Hamiltonian.

A bounded **methods** study against the certified classical reference remains legitimate —
an exactly-known ground state is an unusually good calibration target for SQD-style
determinant selection — but it must be framed as methodology, not advantage, and should
consume no new HQC without separate approval.
