#!/usr/bin/env bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
if [[ -e results/2fe2s_dmrg_core_benchmark/run_18core.json || -e results/2fe2s_dmrg_core_benchmark/run_36core.json || -e results/2fe2s_dmrg_core_benchmark/scratch_18core || -e results/2fe2s_dmrg_core_benchmark/scratch_36core ]]; then
  echo "Benchmark outputs already exist; refusing to overwrite them." >&2
  exit 2
fi
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
if [[ ! -f results/2fe2s_dmrg_core_benchmark/initial_state.json ]]; then
  .venv/bin/python results/2fe2s_dmrg_core_benchmark/benchmark.py init
fi
export OMP_NUM_THREADS=18
numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o results/2fe2s_dmrg_core_benchmark/time_18core.txt \
  .venv/bin/python results/2fe2s_dmrg_core_benchmark/benchmark.py run --cores 18 \
  > results/2fe2s_dmrg_core_benchmark/run_18core.log 2>&1
export OMP_NUM_THREADS=36
numactl --physcpubind=0-35 --membind=0,1 /usr/bin/time -v -o results/2fe2s_dmrg_core_benchmark/time_36core.txt \
  .venv/bin/python results/2fe2s_dmrg_core_benchmark/benchmark.py run --cores 36 \
  > results/2fe2s_dmrg_core_benchmark/run_36core.log 2>&1
