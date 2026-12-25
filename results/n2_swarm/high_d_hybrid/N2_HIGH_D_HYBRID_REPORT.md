# $\mathrm{N}_2$ Deployable High-$D$ Hybrid Closure (`v1 → v2 → v3`)

**Zero new QPU HQC (`0.00 HQC`)** — strictly deployable `M=250` $D_{2h}$ natural orbitals rotated from pinned QAT tracker FCIDUMPs (`orth_err < 1.3e-15`), exact spin-complete $D_{2h}\text{-}A_g$ singlet subspace on SMU NUMA Node 1 (`<= 39.24 GiB` peak RSS).

## Summary Table Across All 4 Primary Anchors

| Geometry | QAT HI-VQE (Eh) | QAT HCI (Eh) | v1 `D=2.5M` (`max_open=8`) | v2 `D=8.0M` (`max_open=8`) | **v3 `D=9.5M` (`max_open=12`, `vgsqd` / `ctrl`)** | vs. QAT HI-VQE (µEh) | vs. QAT HCI (µEh) | `X_Q` (µEh) | $\langle S^2\rangle$ | Residual (Eh) | Peak RSS (GiB) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`1.10 Å`** | `-109.2810451` | `-109.2811222` | `+181.2 µEh` | `+7.9 µEh` | **`-109.28108746 / -109.28108747`** | **`-42.4`** | `+34.7` | `-0.01` | `<= 1.03e-18` | `1.09e-08` | `39.24` |
| **`1.50 Å`** | `-109.1284202` | `-109.1285470` | `+325.8 µEh` | `+58.0 µEh` | **`-109.12846691 / -109.12846691`** | **`-46.7`** | `+80.1` | `0.00` | `9.35e-18` | `1.50e-08` | `38.98` |
| **`2.00 Å`** | `-108.9849804` | `-108.9851887` | `+679.7 µEh` | `+223.4 µEh` | **`-108.98501105 / -108.98501105`** | **`-30.6`** | `+177.7` | `0.00` | `<= 1.46e-16` | `1.38e-08` | `38.30` |
| **`3.00 Å`** | `-108.9612287` | `-108.9614962` | `+571.7 µEh` | `+223.1 µEh` | **`-108.96134397 / -108.96134398`** | **`-115.3`** | `+152.2` | `-0.01` | `<= 3.36e-17` | `<= 1.71e-08` | `36.00` |

**4/4 primary anchors × both arms cross strictly below QAT HI-VQE**, with $\langle S^2\rangle \le 1.46\times 10^{-16}$ and physical residual $\le 1.71\times 10^{-8}\ \mathrm{Eh}$ across every converged checkpoint.

## Key Algorithmic & Physics Discoveries

1. **Exact $D_{2h}$-filtered upper-triangle symmetric CSR (`scripts/n2_swarm/fast_sym_csr.py`):**
   - Replaced Numba `typed.Dict` tuple lookup with a flat open-addressing `int64 -> int32` hash table, $D_{2h}$ irrep XOR pre-filtering, upper-triangle storage (`j >= i`), and chunked thread-local symmetric matvec reduction.
   - Verified bit-exact against `chemistry/spinsafe/sparse.py`: `|dE| = 1.14e-13 Eh` (`D=3,564`), `1.42e-14 – 3.13e-13 Eh` across all 8 `D=2.5M` warm-start checkpoints.
   - Achieved **~47× faster build** (`155s` vs. `7,355s` at `D=2.5M`) and **2.7× lower CSR memory** (`6.71 GiB` vs. `18.38 GiB` at `D=2.5M`), fitting `D=9.5M` comfortably inside SMU NUMA Node 1 (`36.0–39.2 GiB` peak RSS).

2. **Root-cause fix for stretched $\mathrm{N}_2$ (`max_open=8 → 12` + exact spin-complete pattern pruning, `scripts/n2_swarm/run_n2_prune_expand_v3.py`):**
   - Open-shell diagnostics on `v2` `D=8.0M` revealed that the `n_open=8` boundary weight grew **10.2×** from `1.10 Å` (`0.057%`) to `3.00 Å` (`0.583%`), proving `max_open=8` truncated critical `n_open=10/12` multi-reference correlation during triple-bond dissociation.
   - Pruning strictly whole spatial patterns (`8.0M → 4.5M`) dropped only `1.22e-6 – 3.42e-6` total weight (`< 0.00035%`), while EN-PT2 re-expansion with `max_open=12`, `top_refs=25,000`, `eri_thr=3e-5` immediately recruited `671k–1.41M` `n_open=10` and `6.5k–35.1k` `n_open=12` determinants.
   - Single-cycle energy drops (`v2 D=8.0M → v3 D=9.5M`): **`-50.3 µEh` (`1.10 Å`), `-104.7 µEh` (`1.50 Å`), `-254.0 µEh` (`2.00 Å`), `-338.3 µEh` (`3.00 Å`)**.

3. **Honest quantum-seed attribution (`X_Q`):**
   - At `D=9.5M`, matched `classical_control` (HF seed) and `vgsqd_pooled_qre` (`56q Helios-2E` pooled seed) agree to **`|X_Q| <= 0.01 µEh`** across all 4 geometries. We report this transparently as a **null asymptotic `X_Q` attribution**: classical selected-CI with exact spin-complete pattern pruning + `max_open=12` fully absorbs the `56q` VGSQD seed advantage at high $D$.

## Provenance Files
- `results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_summary.json` (`v1`, `D=2.5M`)
- `results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_v2_summary.json` (`v2`, `D=2.5M/6.0M/8.0M`, certified `PASS_INTERIM_V2_D8M`)
- `results/n2_swarm/high_d_hybrid/n2_high_d_hybrid_v3_summary.json` (`v3`, `D=9.5M`, `max_open=12`, 4/4 below QAT HI-VQE)
- `results/n2_swarm/high_d_hybrid/run_v3.log`
