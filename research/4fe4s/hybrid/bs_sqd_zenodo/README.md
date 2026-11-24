# Zero-HQC reuse of the IBM/RIKEN BS-SQD hardware samples (24 November 2026)

**What this is.** A check of the public sample pools from arXiv:2611.04496 (Zenodo 10.5281/zenodo.23064186)
against classical controls at matched subspace size. All runs used a 2-core / 7 GB VM; no SMU server,
no HQC. Every energy below is a variational upper bound for the stated product space of the stated
Hamiltonian. These are small-subspace diagnostics, not record attempts.

## Provenance

- **Data.** The full deposit is in
  [`benchmarks/external/zenodo_23064186/`](../../../../benchmarks/external/zenodo_23064186/PROVENANCE.md)
  (10 files, 75.2 MB; all MD5 and SHA-256 checks pass). The 24 November VM runs used compact subsets
  extracted before the download (`data/*.bin`, `data/SHA256SUMS`); `scripts/overnight.py` reads the full
  pools directly.
- **Hamiltonians.** Explicit orthogonal rotations from the tracker FCIDUMPs reproduce every integral
  in the deposits to within 4×10⁻¹² Eh. See the [rotation check](../../../../benchmarks/external/zenodo_23064186/PROVENANCE.md).
- **BS-UHF bases.** Rebuilt with our own code (`scripts/bsuhf.py`; the authors' code was read, not run).
  4Fe–4S, from their FCIDUMP and their fragment map: E = −327.08091697, ⟨S²⟩ = 8.877004 (paper −327.08091697,
  8.877003). 2Fe–2S, from the tracker FCIDUMP via our ER localization + AF guess: E = −116.51269170,
  ⟨S²⟩ = 4.893150 (paper −116.51269170, 4.893151).
- **Bit order.** Row = β half then α half, big-endian; rightmost bit of a half = orbital 0. Confirmed by the
  most frequent 2Fe–2S α string (count 34) being the aufbau reference.
- **Solvers.** `scripts/uhf_sci.py` (pyscf selected-CI kernels with separate α/β integrals) matches pyscf
  `direct_uhf` FCI and exact subspace diagonalization to 1e-14. `scripts/uhf_small.py` (explicit
  Slater–Condon, ~200× faster) matches it to 1e-13 on random systems and 5e-10 on 2Fe–2S.
  `scripts/fe_select.py` (second-order string selection) matches a brute-force σ to 1e-16.

## 1. What the hardware pools contain

| Pool | Rows | α in sector | β in sector | Both in sector |
|---|---:|---:|---:|---:|
| 2Fe–2S ibm_fez 500k | 130,964 | 14,154 | 7,666 | 878 |
| 2Fe–2S ibm_fez 100k | 25,945 | 2,912 | 1,505 | 153 |
| 4Fe–4S ibm_kingston (deduplicated) | 1,765,772 | 10,639 | 29,378 | **166** |

Excitation rank of in-sector strings relative to the BS-UHF reference, against strings drawn uniformly
with the right electron count (`results/rank_null_test.json`):

| Pool, spin | Mean rank | Uniform null | Rank 0–1 strings |
|---|---:|---:|---:|
| 2Fe–2S 500k α / β | 3.33 / 3.51 | 3.75 | 487 / 141 |
| 4Fe–4S α / β | 6.64 / 6.46 | 6.75 | **0 / 0** |

- 4Fe–4S electron counts peak at (20, 21) per spin against a target of (27, 27).
- In-sector orbital occupations are flat at 0.70–0.83 for every orbital. The reference has 1 for orbitals
  0–26 and 0 for 27–35, and a uniform draw gives 0.75 everywhere.
- The 166 fully in-sector 4Fe–4S configurations have ⟨x|H|x⟩ mean −321.721 Eh (sd 1.03). Random
  configurations with the same excitation ranks give −321.718 (sd 1.10). The best hardware configuration
  is 3.09 Eh above the reference determinant.

The 4Fe–4S in-sector occupations are near uniform, with a shift toward lower excitation ranks relative
to the uniform draw. The rank-matched control gives similar diagonal energies. The 2Fe–2S in-sector
strings show stronger enrichment at low ranks.

## 2. Matched-subspace comparison

Product spaces A × B with |A| = |B| = K. Arms:
**S** sampled strings (2Fe–2S: top-K by hardware count; 4Fe–4S: lowest rank first plus the reference);
**R** random strings plus the reference (2Fe–2S) or **Rm** random strings with the same rank multiset as S
(4Fe–4S); **H** no samples, second-order string selection grown from the BS-UHF reference;
**SH** H grown from the top-64 sampled strings.

### 2Fe–2S, error above FCI −116.60560912 (mEh)

| d = K² | S (samples) | R (random) | H (no samples) | SH (samples + H) |
|---:|---:|---:|---:|---:|
| 4,096 | 81.38 | 92.82 | **37.84** | 81.38 (seed) |
| 16,384 | 77.63 | 92.87 | **22.35** | 30.26 |
| 65,536 | 74.34 | 92.68 | **12.18** | 13.95 |
| 262,144 | 65.33 | 91.31 | capacity stop | capacity stop |

Reference determinant: +92.92. ⟨S²⟩ (K ≤ 128): S 4.82–4.84, R 4.89, H 4.56–4.62 (no spin completion here).
For context, the paper's one-pass recovery at d ≈ 3×10⁶ gave +51.4 mEh (500k pool), and its multi-step
recovery at d = 2.5×10⁶ gave +4.8 mEh.

### 4Fe–4S, energy below the BS-UHF determinant (mEh)

| d = K² | S (samples) | Rm (rank-matched random) | H (no samples) |
|---:|---:|---:|---:|
| 1,024 | 0.08 | 0.01 | **25.7** |
| 4,096 | 0.08 | 0.13 | **40.9** |
| 16,384 | 0.08 | 0.02 | **59.9** |
| 65,536 | 0.08 | 0.02 | **80.3** (−327.161243 Eh) |

At d = 65,536 the H arm is 78.3 mEh above our M = 3000 DMRG. It is already 37 mEh below the paper's one-pass
raw-pool recovery at d = 10⁸ (−327.124), at 1/1500 of the subspace. The paper's −327.235 needs multi-step
recovery at d = 3×10¹⁰, which this VM cannot test.

## Conclusions

1. On 4Fe–4S, the raw in-sector hardware strings and rank-matched random controls give similar energies
   in the tested spaces. Isolating the contribution of hardware rows to the paper's recovered states
   requires running the same recovery on a matched control at comparable scale.
2. On 2Fe–2S, samples beat random strings by 11–26 mEh at matched d. Hamiltonian-driven selection with no
   samples beats sampled selection by 44–62 mEh, and seeding it with samples does not help (SH is 1.8–7.9 mEh
   worse than H).
3. Consistent with project direction D: a Helios experiment must beat Hamiltonian-driven selection, not
   random strings or frequency ranking.

## Limits

- VM-sized: K ≤ 512 (S/R) and ≤ 256 (H/SH); the cross matrix exceeds 7 GB beyond that.
- No configuration recovery of wrong-count shots; only in-sector strings were used, as transferred.
  The 4Fe–4S S arm uses a low-rank filter that favours the samples.
- Product spaces are not spin-complete; ⟨S²⟩ is reported where computed.
- The 4Fe–4S pool is deduplicated, so shot frequencies are not available.

## Overnight run (full pools, K up to 2048)

`scripts/overnight.py` repeats the comparison on the full pools with a low-memory solver (no dense cross
matrix; verified identical to the dense path) and adds the paper's main lever:

- **REC:** SQD-style configuration recovery of every hardware row. Wrong-count halves are repaired by bit
  flips weighted by an occupation prior that is updated self-consistently, 3 iterations, top-K strings.
  This is our implementation of the rule, not qiskit-addon-sqd.
- **REC_SHUF:** the identical recovery on rows whose bits were shuffled inside each half. This keeps
  every row's electron counts and removes orbital information. Similar REC and REC_SHUF energies
  would indicate little sensitivity to the original orbital assignments in this recovery test.
- **H:** the no-sample PT2 ladder, interleaved so that every K finishes all arms before K doubles.
- **S:** 2Fe-2S top-K hardware strings, as before.

Smoke test at K = 64 (2 cores): 4Fe-4S REC 3.6 mEh below BS-UHF, REC_SHUF 2.1, H 40.9; 2Fe-2S error
REC +81.9, REC_SHUF +82.7, S +81.4, H +37.8 mEh. Low-memory σ costs 1.1 s at K = 512 on 2 cores.

Start it (macOS or Linux; creates `.venv-overnight`, checks checksums and solvers, then detaches):

```
bash research/4fe4s/hybrid/bs_sqd_zenodo/scripts/run_overnight.sh 10 2048   # hours, K max
```

Records stream to `results/overnight_<timestamp>/records.jsonl`; an interrupted run keeps every finished
record.

## Reproduce

```
python -I scripts/bsuhf.py FE4S4_FCIDUMP data/g4.json fe4s4_bsuhf.npz        # BS-UHF, 4Fe-4S
python -I scripts/er_localize.py TRACKER_2FE2S L2.npy g2.json && python -I scripts/bsuhf.py TRACKER_2FE2S g2.json fe2s2_bsuhf.npz L2.npy
python -I scripts/fe2_runs2.py WORKDIR ; python -I scripts/fe4_runs2.py WORKDIR   # expect data/ files in WORKDIR
python -I scripts/null_test.py ; python -I scripts/extrap_check.py
```
`common.py` resolves every path from the repository root. `fe2_runs2.py` and `fe4_runs2.py` are the
as-run VM scripts (WORKDIR layout) kept as provenance. Checks: `python scripts/test_solvers.py` and
`python scripts/test_select.py`. Figures: `python scripts/reporting/build_programme_figures.py` builds
`research/4fe4s/figures/current/bs_sqd_sample_check.*` and `extrapolation_check.*`.
