#!/usr/bin/env bash
set -euo pipefail
cd /home/hclau/quantum_chemistry_main
[[ $(hostname) == LHC-104-070 ]]
[[ $(git branch --show-current) == main ]]
[[ -z $(git status --porcelain --untracked-files=no) ]]
out=${1:?Pass a new absolute campaign output directory}
[[ "$out" == /home/hclau/hybrid_runs/* ]]
[[ ! -e "$out" ]]
# This allocation is specific to the measured 6 November launch. Recheck before future launches.
numactl --hardware
free -h
uptime
ps -eo pid,pcpu,rss,etime,args --sort=-pcpu | head -16 || true
free_kib=$(awk '/MemFree/ {print $4}' /sys/devices/system/node/node3/meminfo)
(( free_kib >= 78 * 1024 * 1024 )) || { echo "NUMA 3 lacks the launch memory margin"; exit 1; }
mkdir -p "$out"
export OMP_NUM_THREADS=18 MKL_NUM_THREADS=18 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=18 PYTHONDONTWRITEBYTECODE=1
nohup numactl --physcpubind=54-71 --membind=3 /home/hclau/quantum_chemistry/.venv/bin/python -u \
  scripts/phase0/run_lowshot_campaign.py \
  --source-record results/phase0_20261104/arm_a_record/arm_a_dmrg_no_M500_hf.json \
  --hamiltonian-metadata /home/hclau/phase0_scratch/out/teachers/fe2s2_phaseB_full_natural.json \
  --out "$out" --threads 18 --max-rss-gib 70 --max-determinants 250000 \
  > "$out/controller.log" 2>&1 < /dev/null &
pid=$!
printf '%s\n' "$pid" > "$out/launch.pid"
git rev-parse HEAD > "$out/launch_commit.txt"
sleep 2
kill -0 "$pid"
ps -p "$pid" -o pid,etime,args
tail -5 "$out/controller.log"
