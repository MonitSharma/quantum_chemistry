# LHC-104-070 Linux Compute Server Runbook

**Host:** `LHC-104-070`  
**Project:** Quantinuum Challenge / 2Fe-2S Budget-SQD / selected-CI recovery  
**Initial characterization date:** 2026-08-20

## Server architecture

- Ubuntu 24.04.4 LTS, x86_64
- Intel Xeon Gold 6154 @ 3.00 GHz
- 4 sockets x 18 physical cores = 72 physical cores
- 2 hardware threads/core = 144 logical CPUs
- 4 NUMA nodes, ~128 GiB each, ~503 GiB total RAM
- ~5.4 TiB filesystem, ~5.2 TiB free during characterization

NUMA CPU layout:

| NUMA | Physical CPUs | SMT siblings |
|---|---|---|
| 0 | `0-17` | `72-89` |
| 1 | `18-35` | `90-107` |
| 2 | `36-53` | `108-125` |
| 3 | `54-71` | `126-143` |

Observed NUMA distance: local `10`, remote `21`.

## General server-use rules

1. Start with physical cores, not SMT.
2. Prefer one NUMA node when the job fits in ~128 GiB.
3. Benchmark before crossing sockets.
4. For multiprocessing selected-CI, keep BLAS/OpenMP threads at 1:
   ```bash
   export OMP_NUM_THREADS=1
   export MKL_NUM_THREADS=1
   export OPENBLAS_NUM_THREADS=1
   export PYTHONHASHSEED=0
   ```
5. If multiple independent jobs exist, prefer one job per NUMA node over forcing one weakly-scaling job across all sockets.
6. Freeze exact Git commit and input hashes before production runs.

## 2Fe-2S selected-CI benchmark

All worker counts produced exactly the same energy, ordered determinant basis hash, and basis size.

| Workers | Placement | Wall time (s) | Speedup vs 1 |
|---:|---|---:|---:|
| 1 | NUMA 0 | 334.208 | 1.000x |
| 4 | NUMA 0 | 291.347 | 1.147x |
| 8 | NUMA 0 | 284.553 | 1.175x |
| 18 | NUMA 0 | **279.718** | **1.195x** |
| 36 | NUMA 0-1 | 294.912 | 1.133x |
| 72 | NUMA 0-3 | 302.663 | 1.104x |

**Production choice for this workflow:** 18 workers on one NUMA node.

First-step timing showed candidate generation parallelized, while scoring remained ~204-206 s and dominated runtime:

| Workers | Candidate generation (s) | Scoring (s) |
|---:|---:|---:|
| 1 | 48.056 | 205.707 |
| 4 | 17.436 | 204.131 |
| 8 | 9.965 | 205.496 |
| 18 | 6.920 | 203.940 |
| 36 | 7.489 | 204.418 |
| 72 | 8.675 | 205.403 |

This implementation therefore benefits from one-socket multiprocessing but not from cross-NUMA scaling.

## Recommended binding

For selected-CI production on NUMA 0:

```bash
numactl --physcpubind=0-17 --membind=0 <command>
```

Other sockets:

```bash
numactl --physcpubind=18-35 --membind=1 <command>
numactl --physcpubind=36-53 --membind=2 <command>
numactl --physcpubind=54-71 --membind=3 <command>
```

## Python environment

Server campaign environment:

- Python 3.12.3
- NumPy 2.4.6
- SciPy 1.17.1
- psutil 7.2.2
- PySCF 2.14.0
- pytest 9.1.1

The repository requirements were documented as tested with Python 3.11, but the server's relevant tests passed on Python 3.12 and S0 reproduced the frozen result.

Validation:

```bash
source .venv-b6/bin/activate
python -m pip check
python -m pytest -q tests/test_dynamic_sci.py tests/test_b5_dice_bitstrings.py
```

Observed: `14 passed`.

## Frozen provenance

Initial B6 execution snapshot:

```text
e928b45bdaf8aa4a17b09a730662ee002c353e0f
```

Canonical FCIDUMP SHA256:

```text
bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
```

Corrected G128 sample archive SHA256:

```text
dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7
```

## S0 reproduction

Linux server result:

```text
energy = -116.41886630099512 Eh
residual = 1.3586886016471268e-13
basis size = 5000
basis hash = aa938272e38572213745d7670edb275566326e55db52e1a018391c6696eecf3d
workers = 18
wall time = 1011.265 s
provider calls = 0
emulator HQC = 0
physical HQC = 0
```

Frozen reference energy:

```text
-116.41886630099515 Eh
```

Absolute energy difference is ~`3e-14 Eh`, with an exactly matching ordered basis hash.

### Gate-validator bug discovered

The scientific S0 result passed, but the gate validator emitted:

```text
REFUSED: candidate mismatch
```

Cause:

- the runner records the candidate under `sample_metadata["candidate"]`
- the validator expected a top-level `payload["candidate"]`

This is a schema-validation bug, not a scientific failure.

**Do not rerun S0 just because of this.** Patch the validator, then validate the existing S0 result.

## `nohup` pattern for long SSH jobs

Use `nohup` so jobs survive closing the local terminal.

```bash
cd ~/quantum_chem/quantinuum-challenge
mkdir -p results/qat_phase_b6_2fe2s/server/logs

STAGE=S1_K10000
LOG="results/qat_phase_b6_2fe2s/server/logs/${STAGE}_$(date +%Y%m%d_%H%M%S).log"
PIDFILE="${LOG%.log}.pid"

nohup env   PYTHON="$PWD/.venv-b6/bin/python"   OMP_NUM_THREADS=1   MKL_NUM_THREADS=1   OPENBLAS_NUM_THREADS=1   PYTHONHASHSEED=0   DRY_RUN=0   STAGE="$STAGE"   MODE=independent   bash scripts/qat_phase_b6/run_server_campaign.sh   > "$LOG" 2>&1 &

PID=$!
echo "$PID" | tee "$PIDFILE"
echo "PID: $PID"
echo "LOG: $LOG"
echo "PID file: $PIDFILE"
```

Check later:

```bash
ps -fp "$(cat path/to/job.pid)"
tail -f path/to/job.log
pgrep -af run_incremental_higher_rank_recovery.py
free -h
numastat -p "$(cat path/to/job.pid)"
```

Stop normally:

```bash
kill "$(cat path/to/job.pid)"
```

Avoid `kill -9` unless necessary and checkpoint consequences are understood.

## Recommended future workflow

1. Freeze code/data and record exact SHA.
2. Verify input hashes.
3. Activate a named environment.
4. Run focused tests.
5. Benchmark representative bounded work.
6. Prefer one-NUMA production if cross-NUMA scaling is weak.
7. Use `nohup` with timestamped logs and PID files.
8. Retain JSON outputs/checkpoints.
9. Keep large scratch data out of normal Git history.
10. Review each scientific stage before promotion.

## Current B6 state

- frozen input hashes: PASS
- Python environment: PASS
- focused tests: 14/14 PASS
- worker determinism: PASS
- best measured worker count: 18
- recommended layout: one NUMA node, physical cores only
- S0 scientific reproduction: PASS
- S0 gate file: blocked only by validator schema bug
- provider calls: 0
- emulator HQC: 0
- physical HQC: 0

Before S1 K=10000:

1. patch validator candidate lookup
2. use physical-core binding for independent mode
3. validate the already-computed S0 JSON
4. confirm `S0_PASS.json`
5. launch S1 K=10000 with `nohup`
6. stop after K=10000 for scientific review
