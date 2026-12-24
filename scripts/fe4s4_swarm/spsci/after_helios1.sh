#!/bin/bash
# Harvest the recorded Helios-1 job (never submits), then run the analysis fixed in run_helios1_500.py.
cd ~/swarm_runs/fe4s4/spsci_v2 || exit 1
PY=~/quantum_chemistry/.venv/bin/python; C="--circuit runs/circuit_er12_G47_b2.json"
export OPENBLAS_NUM_THREADS=8 OMP_NUM_THREADS=4
for i in 1 2 3 4 5; do
  $PY run_helios1_500.py --swarm ~/quantum_chemistry_main/scripts/fe4s4_swarm $C --out runs/helios1_500.json --harvest && break; sleep 120
done
[ -f runs/helios1_500_valid.npz ] || { echo "HARVEST FAILED"; exit 1; }
$PY check_shots.py $C --shots runs/helios1_500.npz --requested 500 --out runs/check_helios1_500.json
$PY - <<'E'
import numpy as np
from run_pools import shuffle
z = np.load("runs/helios1_500_valid.npz"); rng = np.random.default_rng(20261224)
np.savez("runs/helios1_500_shuffled.npz", alphas=shuffle(z["alphas"], rng), betas=shuffle(z["betas"], rng), raw=z["raw"])
E
export OMP_NUM_THREADS=32
for f in helios1_500_valid helios1_500_shuffled; do
  numactl --interleave=all $PY -u pool_run.py --state runs/er12_400k.npz --pool file:runs/$f.npz --carry 1000 --out runs/er3M_$f.json > runs/er3M_$f.log 2>&1 &
done; wait
for f in helios1_500_valid helios1_500_shuffled; do echo "$f $(tr -d '\n' < runs/er3M_$f.json)"; $PY replay_spsci.py runs/er3M_$f.npz --skip-full --lead 60 | tail -1; done
echo ALL DONE
