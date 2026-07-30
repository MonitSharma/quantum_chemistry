# N2 local Windows/WSL runbook

> **2026-07-27 status:** the original local tournament workflow below has
> completed. Use it for reproduction. Current work is noisy Helios replication,
> 24q/28q MPS smokes and matched baselines; see
> `GRAND_PROJECT_ROADMAP.md`. Keep block2 scratch and large result trees on WSL
> ext4, not `/mnt/c`.

This is the no-HPC execution path for the N2-first campaign. It uses the retained
M=1000 block2 MPS already stored on the WSL ext4 filesystem and the canonical
tracker FCIDUMP. It does not rerun DMRG and does not submit Helios jobs.

## What is implemented

1. `run_n2_analysis.py` verifies the result configuration hash, FCIDUMP SHA-256,
   electron/orbital/spin metadata, scratch path, MPS tag, and top bond dimension.
   It then reopens `KET`; there is no random-MPS fallback.
2. CSFs and coefficients come from the retained MPS. The requested sample count is
   drawn from the normalized retained-MPS weight above `--csf-cutoff`.
3. Reduced systems are saved as NPZ files containing the exact reduced Hamiltonian,
   CCSD amplitudes, and FCI reference used by the tournament.
4. `Truncated-LUCJ` retains the strongest configurable fraction of interaction
   pairs in one repetition. `Spanning-Ansatz` uses a maximum-weight spanning tree.
   They are no longer aliases for S and D1.
5. The tournament winner is selected by mean error across seeds, with worst-seed
   error and then two-qubit gate count as tie breakers. A lucky single seed cannot
   win the campaign.

## First run: the 12-qubit gate

Open PowerShell in the repository and run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_n2_local_pipeline.ps1 -Sizes 12q
```

The wrapper uses:

- WSL Ubuntu 2;
- `/home/monitsharma/.venv-block2/bin/python`;
- the retained scratch directory under `/home/monitsharma/n2-weekend`;
- the canonical FCIDUMP under `/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos`;
- `/home/monitsharma/n2-local/retained_mps_analysis` for new artifacts.

Do not move block2 scratch to `/mnt/c`; keep MPS I/O on the WSL ext4 filesystem.

For a fast provenance/checkpoint test without the tournament:

```powershell
.\scripts\run_n2_local_pipeline.ps1 `
  -AnalysisOnly `
  -SampleCsfs 0 `
  -CsfCutoff 0.1 `
  -Sizes 12q
```

## Scale only after the previous size passes

Run 12q first, inspect `TOURNAMENT_SUMMARY.md` and `TOURNAMENT_RESULTS.json`, then
progressively add sizes:

```powershell
.\scripts\run_n2_local_pipeline.ps1 -Sizes 12q,16q
.\scripts\run_n2_local_pipeline.ps1 -Sizes 12q,16q,24q
.\scripts\run_n2_local_pipeline.ps1 -Sizes 12q,16q,24q,28q
```

The 24q and 28q cases are materially more expensive. Do not start them merely
because the smaller inputs were generated; require stable multi-seed improvement
over the random/DMRG-MPS baselines first.

## Separate environment for Helios tooling

The retained-MPS and local tournament smoke tests work in `.venv-block2`. Before
Guppy/HUGR/Nexus compilation, create the fully pinned quantum-tooling environment:

```bash
wsl
cd /mnt/c/Users/monitsharma/Downloads/quantinuum-challenge
~/.local/bin/uv venv --python 3.11 /home/monitsharma/.venv-qtm
~/.local/bin/uv pip sync \
  --python /home/monitsharma/.venv-qtm/bin/python \
  requirements.txt
/home/monitsharma/.venv-qtm/bin/python scripts/check_environment.py --compile-smoke
```

Keep Helios compilation, emulator submission, and hardware authorization as
separate gates after the local tournament. No hardware run is implied by this
workflow.

## Qiskit C API

Do not rewrite the scientific pipeline around the Qiskit C API yet. The expensive
parts here are block2 analysis, state simulation, FCI/selected-CI solves, and
multi-seed repetition; Python circuit-object construction is not the measured
bottleneck. The current local sampling path already delegates simulation to Aer.
Reconsider a C integration only after profiling shows circuit construction or
serialization is a significant fraction of wall time.
