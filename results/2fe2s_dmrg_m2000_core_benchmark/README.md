# 2Fe-2S M=2000 CPU scaling benchmark

This is a short timing benchmark only, not a convergence or production run. It runs two complete zero-noise Block2 DMRG sweeps at M=2000 from cloned copies of the independently replay-certified M=1000 `KET_BEST` checkpoint. Both clones are required to have the same checkpoint file fingerprint before either run begins.

Hamiltonian: canonical (30e,20o) FCIDUMP with SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; SU(2), singlet, C1; existing Fiedler ordering in `benchmark_config.json`. Block2 0.5.3 from the repository `.venv`; `n_threads` equals the physical core count; zero noise; Davidson threshold 1e-9; 2 sweeps; no convergence claim.

18-core binding uses physical CPU IDs 0-17 and NUMA node 0. 36-core binding uses physical CPU IDs 0-35 and NUMA nodes 0,1. These IDs were verified against `lscpu` and `numactl --hardware`; SMT siblings 72-107 are excluded. BLAS/MKL libraries are limited to one thread. The configurations run sequentially.

Files `run_18core.json` and `run_36core.json` are updated after each sweep. `time_*.txt` contains `/usr/bin/time -v` peak RSS, `run_*.log` has Block2 sweep output, and the final `benchmark.csv`/`benchmark.json` summarize both runs. Exact exported variables and launcher commands are written by the detached launcher.

The 18-core DMRG worker completed both sweeps; a Python affinity-set serialization issue occurred afterward while writing optional final metadata. Sweep records were already flushed after each sweep, and peak RSS was recovered from `/usr/bin/time` without rerunning the sweeps. The serialization bug was fixed before the 36-core run. See `benchmark.json` and `REPORT.md`.
