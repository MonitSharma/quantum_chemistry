#!/bin/bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
export OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores OMP_DYNAMIC=FALSE
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=18
export CORE_ORACLE_WORKERS=18 Q1_CPUSET=0-17 Q1_NUMA_NODES=0
exec numactl --physcpubind=0-17 --membind=0 .venv/bin/python scripts/fulqrum_q1/run_benchmark.py --phase backends --root . --out results/fulqrum_q1_2fe2s --k 5000
