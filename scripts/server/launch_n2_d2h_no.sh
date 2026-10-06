#!/usr/bin/env bash
# Launch the N2 D2h + natural-orbital DMRG campaign under nohup, one lane per NUMA node.
# Usage (from the repo root on the server):
#   bash scripts/server/launch_n2_d2h_no.sh                 # defaults below
#   LANES="2:3.00,0.90 3:1.10" LADDER=500:6,1000:6 bash scripts/server/launch_n2_d2h_no.sh
# Re-running with the same CAMPAIGN dir resumes every geometry from its retained MPS.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/n2_d2h_no_campaign_$(date -u +%Y%m%dT%H%M%SZ)}"
LANES="${LANES:-2:3.00,0.90,1.50,2.50,0.80 3:2.00,1.10,1.20,1.00}"
THREADS="${THREADS:-18}"
STACK_GIB="${STACK_GIB:-48}"
LADDER="${LADDER:-500:6,1000:6,2000:6,3000:6,4000:8}"
LIVE_DIR="${LIVE_DIR:-/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz}"
MIN_FREE_GIB="${MIN_FREE_GIB:-80}"
FORCE="${FORCE:-0}"

mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN"
echo "host: $(hostname)  git: $(git -C "$REPO" rev-parse HEAD)  dirty: $(git -C "$REPO" status --porcelain | wc -l) files"
"$PY" - <<'PY'
import numpy, pyscf, pyblock2; print("python deps ok: pyscf", pyscf.__version__)
PY
command -v numactl >/dev/null || { echo "numactl missing"; exit 2; }

# Preflight: per-NUMA free memory and busy CPUs on each lane's node.
for lane in $LANES; do
  node="${lane%%:*}"
  free_mib=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="free:" {print $4}')
  cpus=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="cpus:" {for(i=4;i<=NF;i++) printf "%s,", $i}')
  busy=$(ps -eo psr,pcpu --no-headers | awk -v list=",$cpus" 'index(list, ","$1",") && $2>50 {c++} END {print c+0}')
  echo "NUMA $node: free ${free_mib} MiB, CPUs >50% busy: $busy"
  if [ "$FORCE" != "1" ] && { [ "$free_mib" -lt $((MIN_FREE_GIB*1024)) ] || [ "$busy" -gt 4 ]; }; then
    echo "NUMA $node does not look free (set FORCE=1 to override, or change LANES)"; exit 3
  fi
done

cat > "$CAMPAIGN/LAUNCH_RECEIPT.json" <<JSON
{"campaign": "$CAMPAIGN", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "python": "$PY", "lanes": "$LANES",
 "threads": $THREADS, "stack_gib": $STACK_GIB, "ladder": "$LADDER", "live_dir": "$LIVE_DIR"}
JSON

for lane in $LANES; do
  node="${lane%%:*}"; geoms="${lane#*:}"
  log="$CAMPAIGN/lane_numa${node}.log"
  nohup env OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
    bash -c '
      set -u
      for g in ${0//,/ }; do
        tag=${g/./-}; run="'"$CAMPAIGN"'/R${tag}"
        live="'"$LIVE_DIR"'/n2_${tag}_14e_28o.fcidump"; extra=""
        [ -f "$live" ] && extra="--live-fcidump $live"
        echo "=== $(date -u +%FT%TZ) geometry $g -> $run"
        numactl --cpunodebind='"$node"' --membind='"$node"' "'"$PY"'" "'"$REPO"'/scripts/server/n2_d2h_no_worker.py" \
          --geometry "$g" --run-dir "$run" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"' --ladder "'"$LADDER"'" $extra \
          && numactl --cpunodebind='"$node"' --membind='"$node"' "'"$PY"'" "'"$REPO"'/scripts/server/n2_replay.py" \
               --run-dir "$run" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"' \
          || echo "!!! geometry $g failed with status $?"
      done
      echo "=== $(date -u +%FT%TZ) lane finished"' "$geoms" > "$log" 2>&1 < /dev/null &
  echo $! > "$CAMPAIGN/lane_numa${node}.pid"
  echo "lane NUMA $node ($geoms): PID $(cat "$CAMPAIGN/lane_numa${node}.pid"), log $log"
done
sleep 5
for f in "$CAMPAIGN"/lane_numa*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
echo "status: bash $REPO/scripts/server/status_n2_d2h_no.sh $CAMPAIGN"
