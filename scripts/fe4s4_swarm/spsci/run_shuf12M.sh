#!/bin/bash
# Four more shuffles at 12 M (same settings as g12M_shuffled), and full independent checks of the three stored controls.
cd ~/swarm_runs/fe4s4/spsci_v2 || exit 1
PY=~/quantum_chemistry/.venv/bin/python; export OPENBLAS_NUM_THREADS=8
chk() { OMP_NUM_THREADS=48 numactl --interleave=all $PY -u check_projection.py runs/$1.npz $3 --out runs/$2.json > runs/$2.log 2>&1; }
( for f in shuffled refSD full; do chk g12M_$f check12M_$f "--expect runs/p12M_$f.json"; done
  for s in 1 2 3 4; do while [ ! -f runs/shuf12M_$s.json ] && [ ! -f runs/shuf12M.stop ]; do sleep 5; done; chk shuf12M_$s check_shuf12M_$s; done ) &
for s in 1 2 3 4; do OMP_NUM_THREADS=56 numactl --interleave=all $PY -u pool_run.py --state runs/er12_400k.npz --pool file:runs/shuf$s.npz --carry 1000 --target 12000000 --no-project --out runs/shuf12M_$s.json > runs/shuf12M_$s.log 2>&1; done
touch runs/shuf12M.stop; wait; echo ALL DONE
