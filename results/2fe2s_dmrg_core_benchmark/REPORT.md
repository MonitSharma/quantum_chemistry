# 2Fe–2S Block2 DMRG CPU scaling benchmark

Date: 2026-09-23  
Host: `lhc-server`; Block2 0.5.3; existing repository `.venv`  
Problem: SU(2), 30 electrons / 20 orbitals, singlet, C1; Fiedler ordering  
Hamiltonian SHA-256: `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`

## Results

| Physical cores | NUMA nodes | CPU IDs | M | Start E (Eh) | Sweep 1: s / E / DW | Sweep 2: s / E / DW | Mean s/sweep | Timed sweeps s | Command wall s | Peak RSS GiB | Final E (Eh) |
|---:|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| 18 | 0 | 0-17 | 1000 | -114.1423081835 | 39.54 / -116.2450838013 / 7.61e-11 | 112.56 / -116.5046615652 / 1.4e-05 | 76.05 | 152.10 | 164.99 | 10.62 | -116.5046615652 |
| 36 | 0,1 | 0-35 | 1000 | -114.1423081835 | 28.58 / -116.2463148723 / 8.36e-11 | 95.15 / -116.5030445258 / 1.33e-05 | 61.87 | 123.73 | 132.76 | 13.53 | -116.5030445258 |

36 cores reduced mean sweep time by **18.6%**. Both runs started at exactly -114.1423081835 Eh from the same cloned MPS. Final energies differ by **0.001617 Eh** (1.01 kcal/mol), so close final-energy agreement is not established by this short, unconverged two-sweep run. Final discarded weights are around 1.3–1.4×10⁻⁵.

## Binding and reproducibility

- 18 cores used physical CPU IDs 0–17 on NUMA node 0 with CPU and memory binding to node 0. 36 used IDs 0–35 across nodes 0 and 1 with memory bound to those nodes. SMT siblings 72–107 were excluded.
- Block2 `n_threads` were 18 and 36. `OMP_NUM_THREADS` matched; `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1`.
- GNU `time` reported 1619% and 2938% CPU use; peak RSS was 10.62 and 13.53 GiB. Observed process thread counts matched requested counts; no oversubscription signs.
- No reusable production M=1000 MPS/checkpoint was present. One SU2 M=1000 seed-1234 MPS was generated and cloned. The FCIDUMP hash matches production metadata. Two alternating directions used the existing M=1000 stage’s first two settings: noise 1e-5, Davidson threshold 1e-6.
- Sweep timers exclude driver/MPO setup and initial-state energy evaluation; command wall includes them. Exact commands are in `COMMANDS.txt`; `run.sh`, logs, per-run JSON, GNU time output and topology snapshots are alongside this report.

## Decision

1. **Lower time per sweep:** 36 cores (61.87 s vs 76.05 s).
2. **36-core speedup:** 18.6%.
3. **Energy:** starts match exactly; final energies differ by 0.001617 Eh after two sweeps and are not converged.
4. **NUMA/threading:** requested bindings and thread counts were applied; no oversubscription signs. 36 cores used more RSS.
5. **M=2000 recommendation:** use **18 cores** by default. Doubling cores reduced mean sweep time by only 18.6% and increased memory use; choose 36 only if wall time dominates and a future M=2000 calibration supports it.
