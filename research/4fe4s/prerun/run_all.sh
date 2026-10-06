#!/usr/bin/env bash
# Reproduce the 4Fe-4S pre-run experiments (E1-E6) on one workstation.
# Requires numpy, scipy, pyscf, block2 and psutil, plus FE4S4_FCIDUMP pointing at the
# CAS(54e,36o) FCIDUMP. Logs go to $LOGS; DMRG scratch goes to /root/fe4s4/scratch_* by default.
set -euo pipefail
cd "$(dirname "$0")"
: "${FE4S4_FCIDUMP:?set FE4S4_FCIDUMP to the 4Fe-4S FCIDUMP}"
PY="${PY:-python}"
LOGS="${LOGS:-logs}"
mkdir -p "$LOGS" results

"$PY" -W ignore e1_structure.py        > "$LOGS/e1.log" 2>&1
"$PY" -W ignore e2_broken_symmetry.py  > "$LOGS/e2.log" 2>&1
# E3: two lanes of 10 threads each
( for b in localized_fiedler canonical; do "$PY" -W ignore e3_dmrg_bases.py "$b" --threads 10 > "$LOGS/e3_$b.log" 2>&1; done ) &
( for b in uno_fiedler canonical_fiedler; do "$PY" -W ignore e3_dmrg_bases.py "$b" --threads 10 > "$LOGS/e3_$b.log" 2>&1; done ) &
wait
"$PY" -W ignore e4_spin_ladder.py      > "$LOGS/e4.log" 2>&1
"$PY" -W ignore e5_reduced_models.py   > "$LOGS/e5.log" 2>&1
"$PY" -W ignore e6_csf_compactness.py  > "$LOGS/e6.log" 2>&1
echo "all experiments finished"
