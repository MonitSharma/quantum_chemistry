#!/bin/bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
export OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores OMP_DYNAMIC=FALSE
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export NUMBA_NUM_THREADS=18 CORE_ORACLE_WORKERS=18
export Q1_STARTING_COMMIT=871fd7c9837e4669609912fdec4672d14e576e14
exec numactl --physcpubind=0-17 --membind=0 .venv/bin/python scripts/fulqrum_q1/run_benchmark.py --phase scale --root . --out results/fulqrum_q1_2fe2s --sizes 2000 5000 10000
