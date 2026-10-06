#!/usr/bin/env bash
# 4Fe-4S plan phase P1: SU(2) DMRG baseline in ER-localized orbitals, two lanes under nohup.
#   lane A  random singlet start, seed 1; CPUs on NODE_A (0), memory on MEM_A (0,1), gate MAX_RSS_A (220 GiB)
#   lane B  occupation-biased start from the pre-run 1-RDM, seed 2; NODE_B (2), MEM_B (2), MAX_RSS_B (115 GiB)
# Lane A borrows a second node's memory so M = 2000 fits; each lane's worker stops its ladder
# before a stage whose projected peak RSS exceeds its gate.
# Usage (from the repo root on the server):  bash scripts/server/launch_fe4s4_p1.sh
#   LANES=A bash ...  to launch one lane. Re-running with the same CAMPAIGN resumes each lane.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
FCIDUMP="${FCIDUMP:-/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt}"
BASIS="${BASIS:-$REPO/research/4fe4s/prerun/results/localized_basis.npz}"
OCC_FROM="${OCC_FROM:-$REPO/research/4fe4s/prerun/results/e3_dmrg_localized_fiedler_final.npz}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/fe4s4_p1_dmrg_$(date -u +%Y%m%dT%H%M%SZ)}"
LANES="${LANES:-A B}"
NODE_A="${NODE_A:-0}"; NODE_B="${NODE_B:-2}"
MEM_A="${MEM_A:-0,1}"; MEM_B="${MEM_B:-$NODE_B}"
MAX_RSS_A="${MAX_RSS_A:-220}"; MAX_RSS_B="${MAX_RSS_B:-115}"
THREADS="${THREADS:-18}"
STACK_GIB="${STACK_GIB:-80}"
LADDER="${LADDER:-500:6,1000:6,2000:6}"
MIN_FREE_GIB="${MIN_FREE_GIB:-100}"
FORCE="${FORCE:-0}"

mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN"
echo "host: $(hostname)  git: $(git -C "$REPO" rev-parse HEAD)"
"$PY" -c "import numpy, pyscf, pyblock2; print('python deps ok: pyscf', pyscf.__version__)"
command -v numactl >/dev/null || { echo "numactl missing"; exit 2; }
[ -f "$FCIDUMP" ] || { echo "FCIDUMP not found: $FCIDUMP"; exit 2; }

check_node() {
  local node=$1 free_mib cpus busy
  free_mib=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="free:" {print $4}')
  cpus=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="cpus:" {for(i=4;i<=NF;i++) printf "%s,", $i}')
  busy=$(ps -eo psr,pcpu --no-headers | awk -v list=",$cpus" 'index(list, ","$1",") && $2>50 {c++} END {print c+0}')
  echo "NUMA $node: free ${free_mib} MiB, CPUs >50% busy: $busy"
  if [ "$FORCE" != "1" ] && { [ "$free_mib" -lt $((MIN_FREE_GIB*1024)) ] || [ "$busy" -gt 4 ]; }; then
    echo "NUMA $node does not look free (FORCE=1 to override, or set NODE_A/NODE_B)"; exit 3
  fi
}

cat > "$CAMPAIGN/LAUNCH_RECEIPT.json" <<JSON
{"campaign": "$CAMPAIGN", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "python": "$PY", "fcidump": "$FCIDUMP", "basis": "$BASIS",
 "lanes": "$LANES", "node_a": $NODE_A, "mem_a": "$MEM_A", "max_rss_a": $MAX_RSS_A,
 "node_b": $NODE_B, "mem_b": "$MEM_B", "max_rss_b": $MAX_RSS_B, "threads": $THREADS, "stack_gib": $STACK_GIB,
 "ladder": "$LADDER"}
JSON

for lane in $LANES; do
  case $lane in
    A) node=$NODE_A; mem=$MEM_A; gate=$MAX_RSS_A; extra="--init random --seed 1" ;;
    B) node=$NODE_B; mem=$MEM_B; gate=$MAX_RSS_B; extra="--init occ --occ-from $OCC_FROM --seed 2" ;;
    *) echo "unknown lane $lane"; exit 2 ;;
  esac
  for m in ${mem//,/ }; do check_node "$m"; done
  run="$CAMPAIGN/lane_$lane"; log="$CAMPAIGN/lane_$lane.log"
  mkdir -p "$run"
  nohup env OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
    numactl --cpunodebind="$node" --membind="$mem" bash -c '
      set -e
      cd "'"$REPO"'/scripts/server"
      "'"$PY"'" fe4s4_dmrg_worker.py --fcidump "'"$FCIDUMP"'" --basis "'"$BASIS"'" --run-dir "'"$run"'" \
        --threads '"$THREADS"' --stack-gib '"$STACK_GIB"' --max-rss-gib '"$gate"' --ladder "'"$LADDER"'" '"$extra"'
      "'"$PY"'" fe4s4_replay.py --run-dir "'"$run"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
      echo "=== $(date -u +%FT%TZ) lane finished"' > "$log" 2>&1 < /dev/null &
  echo $! > "$CAMPAIGN/lane_$lane.pid"
  echo "lane $lane on NUMA CPUs $node, memory $mem, gate $gate GiB: PID $(cat "$CAMPAIGN/lane_$lane.pid"), log $log"
done
sleep 5
for f in "$CAMPAIGN"/lane_*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
echo "status: bash $REPO/scripts/server/status_fe4s4_p1.sh $CAMPAIGN"
