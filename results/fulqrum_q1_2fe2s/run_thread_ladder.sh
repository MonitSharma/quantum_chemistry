#!/bin/bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
K=5000
OUT=results/fulqrum_q1_2fe2s
for N in 1 9 18 36; do
  export OMP_NUM_THREADS=$N OMP_PROC_BIND=close OMP_PLACES=cores OMP_DYNAMIC=FALSE
  export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=$N
  if [ "$N" -le 18 ]; then
    export Q1_CPUSET=0-$((N-1)) Q1_NUMA_NODES=0
    numactl --physcpubind="$Q1_CPUSET" --membind="$Q1_NUMA_NODES" .venv/bin/python scripts/fulqrum_q1/tune_threads.py --k "$K" --out "$OUT"
  else
    export Q1_CPUSET=0-35 Q1_NUMA_NODES=0,1
    numactl --physcpubind="$Q1_CPUSET" --membind="$Q1_NUMA_NODES" .venv/bin/python scripts/fulqrum_q1/tune_threads.py --k "$K" --out "$OUT"
  fi
done
