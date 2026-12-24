#!/bin/bash
# 12 M determinants for the Helios-1 pool and its controls. Growth runs one at a time (memory); projections need little memory and overlap.
cd ~/swarm_runs/fe4s4/spsci_v2 || exit 1
PY=~/quantum_chemistry/.venv/bin/python; export OPENBLAS_NUM_THREADS=8
grow() { OMP_NUM_THREADS=56 numactl --interleave=all $PY -u pool_run.py --state runs/er12_400k.npz --pool $2 $3 --target 12000000 --no-project --out runs/g12M_$1.json > runs/g12M_$1.log 2>&1; }
proj() { OMP_NUM_THREADS=28 numactl --interleave=all $PY -u pool_run.py --state runs/g12M_$1.npz --pool full --no-grow --out runs/p12M_$1.json > runs/p12M_$1.log 2>&1; }
grow helios1 file:runs/helios1_500_valid.npz "--carry 1000"; proj helios1 &
grow shuffled file:runs/helios1_500_shuffled.npz "--carry 1000"; proj shuffled &
grow refSD refSD "--carry 1000"; wait -n; proj refSD &
grow full full ""; wait -n; proj full &
wait; echo ALL DONE
