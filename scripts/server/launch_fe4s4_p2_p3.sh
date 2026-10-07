#!/usr/bin/env bash
# 4Fe-4S plan phases P2 and P3-check, launched together under nohup.
#   P2  split-localized natural orbitals from P1 lane A's 1-RDM, then a warm SU(2) ladder
#       500 -> 1000 -> 2000 -> 3000 (four points for extrapolation). CPUs on P2_CPUS (0,1),
#       memory on P2_MEM (0,1,2,3), projected-RSS gate P2_MAX_RSS (400 GiB).
#   P3  spin coupling and charges of the retained P1 lane B, then lane A, MPS (on copies).
#       CPUs on P3_CPUS (3), memory on P3_MEM (2,3).
# Usage (repo root on the server):  P1=results/fe4s4_p1_dmrg_... bash scripts/server/launch_fe4s4_p2_p3.sh
# Re-running with the same CAMPAIGN resumes P2 from its retained MPS; finished P3 checks are skipped.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
: "${P1:?set P1 to the P1 campaign directory}"
P1="$(cd "$P1" && pwd)"
FCIDUMP="${FCIDUMP:-/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt}"
LOC="${LOC:-$REPO/research/4fe4s/prerun/results/localized_basis.npz}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/fe4s4_p2_p3_$(date -u +%Y%m%dT%H%M%SZ)}"
P2_CPUS="${P2_CPUS:-0,1}"; P2_MEM="${P2_MEM:-0,1,2,3}"; P2_THREADS="${P2_THREADS:-36}"; P2_MAX_RSS="${P2_MAX_RSS:-400}"
P3_CPUS="${P3_CPUS:-3}"; P3_MEM="${P3_MEM:-2,3}"; P3_THREADS="${P3_THREADS:-18}"
LADDER="${LADDER:-500:6,1000:6,2000:6,3000:6}"
STACK_GIB="${STACK_GIB:-80}"
JOBS="${JOBS:-P2 P3}"

for lane in A B; do
  [ "$(python3 -c "import json;print(json.load(open('$P1/lane_$lane/progress.json'))['status'])")" = replayed ] \
    || { echo "P1 lane $lane is not replayed"; exit 2; }
done
busy=$(ps -eo pcpu --no-headers | awk '$1>50 {c++} END {print c+0}')
[ "${FORCE:-0}" = 1 ] || [ "$busy" -le 4 ] || { echo "$busy busy CPUs; FORCE=1 to override"; exit 3; }
mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN   git: $(git -C "$REPO" rev-parse HEAD)"
numactl -H | grep free
cat > "$CAMPAIGN/LAUNCH_RECEIPT.json" <<JSON
{"campaign": "$CAMPAIGN", "p1": "$P1", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "fcidump": "$FCIDUMP", "jobs": "$JOBS",
 "p2": {"cpus": "$P2_CPUS", "mem": "$P2_MEM", "threads": $P2_THREADS, "max_rss_gib": $P2_MAX_RSS, "ladder": "$LADDER"},
 "p3": {"cpus": "$P3_CPUS", "mem": "$P3_MEM", "threads": $P3_THREADS}}
JSON

for job in $JOBS; do
  case $job in
    P2)
      nohup env OMP_NUM_THREADS="$P2_THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
        numactl --cpunodebind="$P2_CPUS" --membind="$P2_MEM" bash -c '
          set -e
          cd "'"$REPO"'/scripts/server"
          B="'"$CAMPAIGN"'/p2_split_no_basis.npz"
          [ -f "$B" ] || "'"$PY"'" fe4s4_split_no_basis.py --fcidump "'"$FCIDUMP"'" --loc-basis "'"$LOC"'" \
              --rdm "'"$P1"'/lane_A/rdm1_localized.npz" --out "$B"
          "'"$PY"'" fe4s4_dmrg_worker.py --fcidump "'"$FCIDUMP"'" --basis "$B" --run-dir "'"$CAMPAIGN"'/p2_split_no" \
            --threads '"$P2_THREADS"' --stack-gib '"$STACK_GIB"' --max-rss-gib '"$P2_MAX_RSS"' --ladder "'"$LADDER"'" --init random --seed 1
          "'"$PY"'" fe4s4_replay.py --run-dir "'"$CAMPAIGN"'/p2_split_no" --threads '"$P2_THREADS"' --stack-gib '"$STACK_GIB"'
          echo "=== $(date -u +%FT%TZ) P2 finished"' > "$CAMPAIGN/p2.log" 2>&1 < /dev/null &
      echo $! > "$CAMPAIGN/p2.pid"; echo "P2: PID $(cat "$CAMPAIGN/p2.pid"), log $CAMPAIGN/p2.log" ;;
    P3)
      nohup env OMP_NUM_THREADS="$P3_THREADS" MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1 \
        numactl --cpunodebind="$P3_CPUS" --membind="$P3_MEM" bash -c '
          set -e
          cd "'"$REPO"'/scripts/server"
          for lane in B A; do
            out="'"$CAMPAIGN"'/p3_lane_$lane"
            [ -f "$out/spin_check.json" ] && continue
            "'"$PY"'" fe4s4_spin_check.py --source-run "'"$P1"'/lane_$lane" --out-dir "$out" --sites "'"$LOC"'" \
              --threads '"$P3_THREADS"' --stack-gib '"$STACK_GIB"'
          done
          echo "=== $(date -u +%FT%TZ) P3 finished"' > "$CAMPAIGN/p3.log" 2>&1 < /dev/null &
      echo $! > "$CAMPAIGN/p3.pid"; echo "P3: PID $(cat "$CAMPAIGN/p3.pid"), log $CAMPAIGN/p3.log" ;;
  esac
done
sleep 5
for f in "$CAMPAIGN"/p*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
