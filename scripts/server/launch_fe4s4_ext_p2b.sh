#!/usr/bin/env bash
# 4Fe-4S: extend P1 lane A to M = 3000 (fourth extrapolation point) and rerun P2 in the ground basin.
#   ext  copy of P1 lane A (source untouched), ladder continues to M 3000, polish, replay, spin check.
#        CPUs on EXT_CPUS (0,1,2), memory on EXT_MEM (0,1,2,3), projected-RSS gate EXT_MAX_RSS (420 GiB).
#   p2b  P2 split-localized natural orbitals ordered for the Fe1-Fe2 / Fe3-Fe4 coupling (the P3 ground
#        basin), M 500 -> 1000, replay, spin check. CPUs and memory on P2B_NODE (3), gate 110 GiB.
# Usage (repo root on the server):
#   P1A=results/fe4s4_p1_.../lane_A P2BASIS=results/fe4s4_p2_p3_.../p2_split_no_basis.npz \
#     bash scripts/server/launch_fe4s4_ext_p2b.sh
# Re-running with the same CAMPAIGN resumes both jobs.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
FCIDUMP="${FCIDUMP:-/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt}"
LOC="${LOC:-$REPO/research/4fe4s/prerun/results/localized_basis.npz}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/fe4s4_ext_p2b_$(date -u +%Y%m%dT%H%M%SZ)}"
: "${P1A:?set P1A to the P1 lane A run}"; : "${P2BASIS:?set P2BASIS to the P2 basis npz}"
P1A="$(cd "$REPO" && readlink -f "$P1A")"; P2BASIS="$(cd "$REPO" && readlink -f "$P2BASIS")"
EXT_CPUS="${EXT_CPUS:-0,1,2}"; EXT_MEM="${EXT_MEM:-0,1,2,3}"; EXT_THREADS="${EXT_THREADS:-54}"; EXT_MAX_RSS="${EXT_MAX_RSS:-420}"
EXT_LADDER="${EXT_LADDER:-500:6,1000:6,2000:6,3000:6}"
P2B_NODE="${P2B_NODE:-3}"; P2B_THREADS="${P2B_THREADS:-18}"; P2B_LADDER="${P2B_LADDER:-500:6,1000:6}"
STACK_GIB="${STACK_GIB:-80}"
JOBS="${JOBS:-ext p2b}"

busy=$(ps -eo pcpu --no-headers | awk '$1>50 {c++} END {print c+0}')
[ "${FORCE:-0}" = 1 ] || [ "$busy" -le 4 ] || { echo "$busy busy CPUs; FORCE=1 to override"; exit 3; }
mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN   git: $(git -C "$REPO" rev-parse HEAD)"
numactl -H | grep free
for job in $JOBS; do
  cat > "$CAMPAIGN/LAUNCH_RECEIPT_$job.json" <<JSON
{"campaign": "$CAMPAIGN", "job": "$job", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "fcidump": "$FCIDUMP", "p1_lane_a": "$P1A", "p2_basis": "$P2BASIS",
 "ext": {"cpus": "$EXT_CPUS", "mem": "$EXT_MEM", "threads": $EXT_THREADS, "max_rss_gib": $EXT_MAX_RSS, "ladder": "$EXT_LADDER"},
 "p2b": {"node": $P2B_NODE, "threads": $P2B_THREADS, "ladder": "$P2B_LADDER"}}
JSON
  case $job in
    ext)
      run="$CAMPAIGN/laneA_to_M3000"
      nohup env OMP_NUM_THREADS="$EXT_THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
        numactl --cpunodebind="$EXT_CPUS" --membind="$EXT_MEM" bash -c '
          set -e
          cd "'"$REPO"'/scripts/server"
          "'"$PY"'" fe4s4_extend_run.py --source-run "'"$P1A"'" --run-dir "'"$run"'"
          "'"$PY"'" fe4s4_dmrg_worker.py --fcidump "'"$FCIDUMP"'" --basis "'"$LOC"'" --run-dir "'"$run"'" \
            --threads '"$EXT_THREADS"' --stack-gib '"$STACK_GIB"' --max-rss-gib '"$EXT_MAX_RSS"' --ladder "'"$EXT_LADDER"'"
          "'"$PY"'" fe4s4_replay.py --run-dir "'"$run"'" --threads '"$EXT_THREADS"' --stack-gib '"$STACK_GIB"'
          [ -f "'"$run"'_spin/spin_check.json" ] || "'"$PY"'" fe4s4_spin_check.py --source-run "'"$run"'" \
            --out-dir "'"$run"'_spin" --sites "'"$LOC"'" --threads '"$EXT_THREADS"' --stack-gib '"$STACK_GIB"'
          echo "=== $(date -u +%FT%TZ) extension finished"' > "$CAMPAIGN/ext.log" 2>&1 < /dev/null &
      echo $! > "$CAMPAIGN/ext.pid"; echo "ext: PID $(cat "$CAMPAIGN/ext.pid")" ;;
    p2b)
      run="$CAMPAIGN/p2b_split_no_12_34"
      nohup env OMP_NUM_THREADS="$P2B_THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
        numactl --cpunodebind="$P2B_NODE" --membind="$P2B_NODE" bash -c '
          set -e
          cd "'"$REPO"'/scripts/server"
          [ -f "'"$CAMPAIGN"'/p2b_orders/order_12_34.json" ] || "'"$PY"'" fe4s4_pairing_orders.py --fcidump "'"$FCIDUMP"'" \
            --loc-basis "'"$LOC"'" --run-basis "'"$P2BASIS"'" --pairings 12_34 --out-dir "'"$CAMPAIGN"'/p2b_orders"
          "'"$PY"'" fe4s4_dmrg_worker.py --fcidump "'"$FCIDUMP"'" --basis "'"$P2BASIS"'" --run-dir "'"$run"'" \
            --threads '"$P2B_THREADS"' --stack-gib '"$STACK_GIB"' --max-rss-gib 110 --ladder "'"$P2B_LADDER"'" \
            --init random --seed 1 --order-file "'"$CAMPAIGN"'/p2b_orders/order_12_34.json"
          "'"$PY"'" fe4s4_replay.py --run-dir "'"$run"'" --threads '"$P2B_THREADS"' --stack-gib '"$STACK_GIB"'
          [ -f "'"$run"'_spin/spin_check.json" ] || "'"$PY"'" fe4s4_spin_check.py --source-run "'"$run"'" \
            --out-dir "'"$run"'_spin" --sites "'"$LOC"'" --run-basis "'"$P2BASIS"'" --threads '"$P2B_THREADS"' --stack-gib '"$STACK_GIB"'
          echo "=== $(date -u +%FT%TZ) P2b finished"' > "$CAMPAIGN/p2b.log" 2>&1 < /dev/null &
      echo $! > "$CAMPAIGN/p2b.pid"; echo "p2b: PID $(cat "$CAMPAIGN/p2b.pid")" ;;
  esac
done
sleep 5
for f in "$CAMPAIGN"/*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
