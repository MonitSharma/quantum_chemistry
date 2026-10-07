#!/usr/bin/env bash
# 4Fe-4S plan phase P3: one SU(2) DMRG lane per Fe-pair coupling, plus a spin check of P2.
#   lanes 12_34, 13_24, 14_23  ER-localized orbitals, pairing-biased order, random singlet start,
#                              M 500 -> 1000, polish, replay, spin check. NUMA nodes from NODES (0 1 2).
#   p2check                    spin check of the stopped P2 run (split natural orbitals, rotated
#                              into the localized basis). NUMA node P2CHECK_NODE (3).
# Usage (repo root on the server):
#   P2=results/fe4s4_p2_p3_.../p2_split_no P2BASIS=results/fe4s4_p2_p3_.../p2_split_no_basis.npz \
#     bash scripts/server/launch_fe4s4_p3.sh
# Re-running with the same CAMPAIGN resumes each lane; finished spin checks are skipped.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
FCIDUMP="${FCIDUMP:-/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt}"
LOC="${LOC:-$REPO/research/4fe4s/prerun/results/localized_basis.npz}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/fe4s4_p3_$(date -u +%Y%m%dT%H%M%SZ)}"
NODES=(${NODES:-0 1 2})
P2CHECK_NODE="${P2CHECK_NODE:-3}"
THREADS="${THREADS:-18}"; STACK_GIB="${STACK_GIB:-80}"; MAX_RSS="${MAX_RSS:-115}"
LADDER="${LADDER:-500:6,1000:6}"
JOBS="${JOBS:-lanes p2check}"

busy=$(ps -eo pcpu --no-headers | awk '$1>50 {c++} END {print c+0}')
[ "${FORCE:-0}" = 1 ] || [ "$busy" -le 4 ] || { echo "$busy busy CPUs; FORCE=1 to override"; exit 3; }
mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN   git: $(git -C "$REPO" rev-parse HEAD)"
numactl -H | grep free
cd "$REPO/scripts/server"
[ -f "$CAMPAIGN/order_12_34.json" ] || "$PY" fe4s4_pairing_orders.py --fcidump "$FCIDUMP" --loc-basis "$LOC" --out-dir "$CAMPAIGN"
cat > "$CAMPAIGN/LAUNCH_RECEIPT.json" <<JSON
{"campaign": "$CAMPAIGN", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "fcidump": "$FCIDUMP", "jobs": "$JOBS", "nodes": "${NODES[*]}",
 "p2check_node": $P2CHECK_NODE, "threads": $THREADS, "max_rss_gib": $MAX_RSS, "ladder": "$LADDER",
 "p2": "${P2:-}", "p2_basis": "${P2BASIS:-}"}
JSON

for job in $JOBS; do
  case $job in
    lanes)
      i=0
      for pair in 12_34 13_24 14_23; do
        node=${NODES[$i]}; i=$((i + 1)); run="$CAMPAIGN/pair_$pair"
        nohup env OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
          numactl --cpunodebind="$node" --membind="$node" bash -c '
            set -e
            cd "'"$REPO"'/scripts/server"
            "'"$PY"'" fe4s4_dmrg_worker.py --fcidump "'"$FCIDUMP"'" --basis "'"$LOC"'" --run-dir "'"$run"'" \
              --threads '"$THREADS"' --stack-gib '"$STACK_GIB"' --max-rss-gib '"$MAX_RSS"' --ladder "'"$LADDER"'" \
              --init random --seed 1 --order-file "'"$CAMPAIGN"'/order_'"$pair"'.json"
            "'"$PY"'" fe4s4_replay.py --run-dir "'"$run"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
            [ -f "'"$run"'_spin/spin_check.json" ] || "'"$PY"'" fe4s4_spin_check.py --source-run "'"$run"'" \
              --out-dir "'"$run"'_spin" --sites "'"$LOC"'" --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
            echo "=== $(date -u +%FT%TZ) lane finished"' > "$CAMPAIGN/pair_$pair.log" 2>&1 < /dev/null &
        echo $! > "$CAMPAIGN/pair_$pair.pid"; echo "pair $pair on NUMA $node: PID $(cat "$CAMPAIGN/pair_$pair.pid")"
      done ;;
    p2check)
      : "${P2:?set P2 to the P2 run directory}"; : "${P2BASIS:?set P2BASIS to the P2 basis npz}"
      P2="$(cd "$REPO" && cd "$P2" && pwd)"; P2BASIS="$(cd "$REPO" && readlink -f "$P2BASIS")"
      nohup env OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
        numactl --cpunodebind="$P2CHECK_NODE" --membind="$P2CHECK_NODE" bash -c '
          set -e
          cd "'"$REPO"'/scripts/server"
          "'"$PY"'" fe4s4_spin_check.py --source-run "'"$P2"'" --out-dir "'"$CAMPAIGN"'/p2_spin" --sites "'"$LOC"'" \
            --run-basis "'"$P2BASIS"'" --allow-unreplayed --threads '"$THREADS"' --stack-gib '"$STACK_GIB"'
          echo "=== $(date -u +%FT%TZ) P2 spin check finished"' > "$CAMPAIGN/p2_spin.log" 2>&1 < /dev/null &
      echo $! > "$CAMPAIGN/p2_spin.pid"; echo "P2 spin check on NUMA $P2CHECK_NODE: PID $(cat "$CAMPAIGN/p2_spin.pid")" ;;
  esac
done
sleep 5
for f in "$CAMPAIGN"/*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
