#!/usr/bin/env bash
# Rerun one N2 geometry in refined natural orbitals taken from a finished campaign run.
# Usage (from the repo root on the server):
#   SOURCE=results/n2_d2h_no_campaign_.../R1-50 GEOM=1.50 NODE=2 bash scripts/server/launch_n2_refined_no.sh
# Re-running with the same RUN resumes the ladder from its retained MPS.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
: "${SOURCE:?set SOURCE to the finished run directory}"
: "${GEOM:?set GEOM, e.g. 1.50}"
NODE="${NODE:-2}"
THREADS="${THREADS:-18}"
STACK_GIB="${STACK_GIB:-60}"
LADDER="${LADDER:-500:6,1000:6,2000:6,3000:6,4000:8,5000:6}"
RUN="${RUN:-$REPO/results/n2_refined_no_$(date -u +%Y%m%dT%H%M%SZ)/R${GEOM/./-}}"
MIN_FREE_GIB="${MIN_FREE_GIB:-100}"
FORCE="${FORCE:-0}"

mkdir -p "$RUN"
free_mib=$(numactl -H | awk -v n="$NODE" '$1=="node" && $2==n && $3=="free:" {print $4}')
cpus=$(numactl -H | awk -v n="$NODE" '$1=="node" && $2==n && $3=="cpus:" {for(i=4;i<=NF;i++) printf "%s,", $i}')
busy=$(ps -eo psr,pcpu --no-headers | awk -v list=",$cpus" 'index(list, ","$1",") && $2>50 {c++} END {print c+0}')
echo "NUMA $NODE: free ${free_mib} MiB, CPUs >50% busy: $busy"
if [ "$FORCE" != "1" ] && { [ "$free_mib" -lt $((MIN_FREE_GIB*1024)) ] || [ "$busy" -gt 4 ]; }; then
  echo "NUMA $NODE does not look free (FORCE=1 to override)"; exit 3
fi
cat > "$(dirname "$RUN")/LAUNCH_RECEIPT_${GEOM/./-}.json" <<JSON
{"run": "$RUN", "source": "$SOURCE", "geometry": "$GEOM", "host": "$(hostname)",
 "git_sha": "$(git -C "$REPO" rev-parse HEAD)", "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
 "node": $NODE, "threads": $THREADS, "stack_gib": $STACK_GIB, "ladder": "$LADDER"}
JSON
log="$RUN/refined.log"
nohup env OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
  numactl --cpunodebind="$NODE" --membind="$NODE" bash -c '
    set -e
    cd "'"$REPO"'/scripts/server"
    "'"$PY"'" n2_refine_no.py --source-run "'"$SOURCE"'" --run-dir "'"$RUN"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
    "'"$PY"'" n2_d2h_no_worker.py --geometry '"$GEOM"' --run-dir "'"$RUN"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"' --ladder "'"$LADDER"'"
    "'"$PY"'" n2_replay.py --run-dir "'"$RUN"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
    echo "=== $(date -u +%FT%TZ) refined run finished"' > "$log" 2>&1 < /dev/null &
echo $! > "$RUN/refined.pid"
sleep 5
kill -0 "$(cat "$RUN/refined.pid")" && echo "alive: PID $(cat "$RUN/refined.pid"), log $log" || { echo "NOT RUNNING"; tail -20 "$log"; exit 1; }
