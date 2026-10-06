# 2Fe–2S zero-HQC core-oracle progress snapshot

**Snapshot:** 2026-09-26 04:35 SGT
**Branch:** `2fe2s`
**Purpose:** interim status of the classical core-embedding feasibility gate. This is a frozen progress snapshot, not the final gate decision; the two `nohup` oracle processes are still running.

## At a glance

- **64 of 70 planned selected-space points are complete**: 32/35 for each core (91% by point count). Three n=1,000 CT2 caps remain for each core.
- Both n=500 CT2 grids have completed through cap 50,000. Core10: K=89,202, E=−116.43672637613466 Eh, 7,808 s wall time, 58.18 GB peak RSS. Core12: K=82,661, E=−116.42957370223795 Eh, 6,376 s, 40.08 GB peak RSS.
- The n=1,000 L1 baselines are complete: core10 K=74,260, E=−116.34358938472664 Eh, 6,434 s; core12 K=62,648, E=−116.37022494860632 Eh, 4,708 s.
- The best completed points are the n=500, cap=50,000 CT2 spaces. They remain 167.956 mEh (core10) and 175.108 mEh (core12) above HI-VQE (−116.6046821 Eh); neither reaches the 100 µEh stretch target.
- **No GO/NO-GO decision has been issued.** The remaining n=1,000 CT2 caps and independent checks are still pending; thresholds are unchanged.
- No provider API, circuit emulator, or quantum hardware has been used. HQC spent: zero.

## What this work is doing

The question is whether a perfect sampler for a frozen 10- or 12-orbital core could, after adding a controlled set of environment excitations and solving the resulting selected space classically, beat the accepted HI-VQE energy. This is an intentionally generous classical **oracle ceiling**, not a prediction that a quantum sampler will find the oracle configurations.

Stage 0 computed retained-state orbital diagnostics and froze core10/core12. Stage 1 solved each core exactly, embedded its ranked core configurations into the full 20-orbital Hamiltonian, added L0/L1 and EN-screened CT2 configurations, and solved each full selected space. The full CAS contains 240,374,016 determinants; the active ceiling for a selected space is 1,000,000.

The run uses the frozen canonical parent FCIDUMP, SHA-256:

```text
bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
```

The reference is the independently replayed Phase-B Rayleigh value, `−116.60560912042881 Eh`; Phase-B vector SHA-256 is `1afb972c2f3b8e255e9f55b8a9d095b30705511b1497741e9117817b39e2f347`. The full-CAS vector was not used to select orbitals or core configurations.

## Stage 0: retained-MPS diagnostics and frozen cores

The retained M=2000 `KET_BEST` replay passed at `−116.60554090347244 Eh`. Its fingerprint is `482a4140604d5729f112e5b2e166f8c4bb6e3c196674fa3e167a3f2f36741649`. The DMRG site-to-canonical order is `[3, 2, 18, 17, 19, 16, 12, 13, 9, 10, 8, 5, 4, 6, 7, 1, 14, 11, 0, 15]`; all reported orbital quantities are mapped to canonical FCIDUMP order.

The installed Block2 true two-orbital MI/NPDM path failed with a pybind conversion error. The pair diagnostic is therefore explicitly a **`number_covariance_proxy`**, not mutual information. The single-orbital entropies and canonical occupations are retained-MPS quantities. The full Stage-0 table and plots are in [the Stage-0 report](../../../../results/2fe2s_core_selection/report.md).

| Frozen candidate | Canonical orbitals | Core sector | Environment max |n−o| | Environment RMS | Closure gate |
|---|---|---:|---:|---:|---|
| core10 | `[2,3,7,11,13,15,16,17,18,19]` | (5α,5β) | 0.412881 | 0.212308 | fail (max tolerance 0.25) |
| core12 | `[2,3,5,7,11,13,14,15,16,17,18,19]` | (7α,7β) | 0.267138 | 0.158206 | fail (max tolerance 0.25) |

Neither core definition was changed after seeing exact core-FCI amplitudes. The core-selection rule and source manifest pin the DMRG state and parent Hamiltonian.

## Exact frozen-core checks

| Core | Core FCIDUMP SHA-256 | Core FCI dimension | Energy (Eh) | Residual (Eh) | ⟨S²⟩ |
|---|---|---:|---:|---:|---:|
| core10 (10e,10o) | `dc5ea1a4a0016078d1536f5ee49dd163bc6b488ad1c9190ce9cbb612a82d90be` | 63,504 | −116.2461847152304 | 4.2170e−8 | 2.5890e−13 |
| core12 (14e,12o) | `8b8f6226bb8d77468fb629b9ce0c3b8e8f0571a4eeb2909729dfbbf1a1f44578` | 627,264 | −116.30306855823433 | 7.5251e−8 | 5.6177e−13 |

Both core Hamiltonian diagonal/off-diagonal embedding-equivalence checks passed at the recorded `1e−10 Eh` tolerance. These exact core results are **ORACLE_ONLY** for any later sampler.

## Stage 1: best completed oracle points

Energy error is `E_selected − E_ref`; lower is better. The HI-VQE gate is `E_selected ≤ −116.6046821 Eh` (0.927020 mEh above the Phase-B reference). HCI is `−116.605425 Eh`; the stretch target is within 100 µEh of `E_ref`.

| Core | n_core | Expansion | K_total | E_selected (Eh) | Error vs E_ref (mEh) | Above HI-VQE (mEh) | Wall time | Peak RSS |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| core10 | 500 | L1 + EN-CT2 cap 50,000 | 89,202 | −116.43672637613466 | 168.882744 | 167.955724 | 7,807.98 s | 58.18 GB |
| core12 | 500 | L1 + EN-CT2 cap 50,000 | 82,661 | −116.42957370223795 | 176.035418 | 175.108398 | 6,376.35 s | 40.08 GB |

Both n=1,000 baselines are also complete:

| Core | n_core | Expansion | K_total | E_selected (Eh) | Error vs E_ref (mEh) | Wall time | Peak RSS |
|---|---:|---|---:|---:|---:|---:|---:|
| core10 | 1,000 | L0 | 1,000 | −116.24423103883032 | 361.378082 | 72.77 s | 53.78 GB |
| core10 | 1,000 | L1 | 74,260 | −116.34358938472664 | 262.019736 | 6,434.23 s | 65.59 GB |
| core12 | 1,000 | L0 | 1,000 | −116.29381928228790 | 311.789838 | 50.94 s | 36.20 GB |
| core12 | 1,000 | L1 | 62,648 | −116.37022494860632 | 235.384172 | 4,707.96 s | 42.93 GB |

Full per-point records—including residuals, selected-space sizes, wall time, peak RSS, sparse-build workers, screening time, hashes and status—are in [`completed_points.csv`](completed_points.csv). The machine-readable cutoff and best points are in [`snapshot.json`](snapshot.json).

## Why this takes longer than the DMRG run

The earlier DMRG timing was for a single MPS optimization at a fixed bond dimension. This gate runs up to 70 separate selected-space calculations across two cores and seven `n_core` values (`10, 20, 50, 100, 250, 500, 1,000`), with L0, L1 and three CT2 caps at each value. Each selected-space point must assemble and diagonalize its own sparse Hamiltonian; cost rises steeply with determinant count. For example, the n=500 cap=50,000 points used K≈83k–89k and took 1.8–2.2 hours. The n=1,000 L1 baselines also took 1.3–1.8 hours. Three still larger n=1,000 CT2 caps remain for each core.

## Active jobs and resources at snapshot time

At the snapshot both original `nohup` parents were still running and CPU-active: PID 49236 (core10, bound to physical CPUs 0–35 across NUMA nodes 0–1; 36 threads) and PID 49327 (core12, bound to physical CPUs 54–71 on NUMA node 3; 18 threads). Their live RSS was about 59.9 GB and 38.5 GB, respectively. Both keep `MKL_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1`; OMP is set to the matching 36/18 thread count.

The state-file labels lag the completed summaries, and the process check found no worker children at that instant. The exact in-progress substep is therefore not claimed. The isolated core12 summary is read from `/tmp/2fe2s-core12-oracle-worktree/`; the validating sync helper is available for completed records. The [status helper](../../../../scripts/status_2fe2s_core_oracle.sh) reports live status.

Both jobs are detached (`nohup`, stdin `/dev/null`, SIGHUP ignored), so disconnecting SSH will not stop them. A server reboot would stop them.

## Figures

![Completed oracle energy error vs n_core](energy_error_vs_n_core.png)

![Completed oracle energy error vs selected-space size](energy_error_vs_selected_size.png)

![Completed oracle points by core](completed_points.png)

All three figures show completed points only. The energy plots include HI-VQE, HCI, 100 µEh, and full-reference lines; the selected-space plot also shows the K=1,000,000 ceiling. This snapshot does not show the eventual GO/NO-GO curve.

## Reproduce this snapshot

From the repository root, with the existing `.venv`:

```bash
.venv/bin/python scripts/analysis/plot_2fe2s_core_oracle_progress.py --output-dir research/2fe2s/progress/2026-09-26
```

It merges `results/2fe2s_core_oracle/summary.csv` and the isolated core12 summary under `/tmp/2fe2s-core12-oracle-worktree/`, de-duplicates by `(core, n_core, level, CT2 cap)`, and writes the snapshot and figures to the specified dated directory. The final gate report will be generated separately after all runs and independent residual checks finish.
