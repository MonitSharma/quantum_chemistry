#!/usr/bin/env bash
# Launch the 2Fe-2S product-space campaign under nohup (one NUMA node per stage).
#   Stage A (exact truncation curve from the Phase-B vector)   NODE_A (default 1)
#   Stage B (classical natural-orbital control ladder)          NODE_B (default 0)
# Usage (from the repo root on the server):  bash scripts/server/launch_2fe2s_product_space.sh
#   STAGES=A bash ...   or   STAGES=B bash ...   to launch one stage only.
#   EXTRA_A="--s2shift 0 --replay" passes options to Stage A (physical solve, fresh-process replay).
# Re-running with the same CAMPAIGN dir resumes completed steps.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
CAMPAIGN="${CAMPAIGN:-$REPO/results/2fe2s_product_space_campaign_$(date -u +%Y%m%dT%H%M%SZ)}"
CI="${CI:-/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/maxspace64/block_003/attempt_001/fci_ritz_vector.npy}"
STAGES="${STAGES:-A B}"
NODE_A="${NODE_A:-1}"; NODE_B="${NODE_B:-0}"
THREADS="${THREADS:-18}"
BUDGET_GIB="${BUDGET_GIB:-40}"
SIZES_A="${SIZES_A:-2000,3000,4000,5000,6000,7000,8000,10000}"
CANON_A="${CANON_A-3500,7000}"  # CANON_A="" skips the canonical sizes
SIZES_B="${SIZES_B:-3500,5000,7000,9000}"
MIN_FREE_GIB="${MIN_FREE_GIB:-90}"
FORCE="${FORCE:-0}"

mkdir -p "$CAMPAIGN"
echo "campaign: $CAMPAIGN"
echo "host: $(hostname)  git: $(git -C "$REPO" rev-parse HEAD)"
"$PY" - <<'PY'
import numba, numpy, pyscf; print("python deps ok: pyscf", pyscf.__version__, "numba", numba.__version__)
PY
command -v numactl >/dev/null || { echo "numactl missing"; exit 2; }
case " $STAGES " in *" A "*) [ -f "$CI" ] || { echo "Phase-B vector not found: $CI (set CI=...)"; exit 2; };; esac

check_node() {
  local node=$1
  local free_mib cpus busy
  free_mib=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="free:" {print $4}')
  cpus=$(numactl -H | awk -v n="$node" '$1=="node" && $2==n && $3=="cpus:" {for(i=4;i<=NF;i++) printf "%s,", $i}')
  busy=$(ps -eo psr,pcpu --no-headers | awk -v list=",$cpus" 'index(list, ","$1",") && $2>50 {c++} END {print c+0}')
  echo "NUMA $node: free ${free_mib} MiB, CPUs >50% busy: $busy"
  if [ "$FORCE" != "1" ] && { [ "$free_mib" -lt $((MIN_FREE_GIB*1024)) ] || [ "$busy" -gt 4 ]; }; then
    echo "NUMA $node does not look free (FORCE=1 to override, or set NODE_A/NODE_B)"; exit 3
  fi
}

launch() {  # stage node command...
  local stage=$1 node=$2; shift 2
  check_node "$node"
  local log="$CAMPAIGN/stage_${stage}.log"
  nohup env NUMBA_NUM_THREADS="$THREADS" OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS="$THREADS" \
      OPENBLAS_NUM_THREADS="$THREADS" PYTHONUNBUFFERED=1 PYTHONHASHSEED=0 \
      numactl --cpunodebind="$node" --membind="$node" "$PY" "$@" > "$log" 2>&1 < /dev/null &
  echo $! > "$CAMPAIGN/stage_${stage}.pid"
  echo "stage $stage on NUMA $node: PID $(cat "$CAMPAIGN/stage_${stage}.pid"), log $log"
}

cat > "$CAMPAIGN/LAUNCH_RECEIPT.json" <<JSON
{"campaign": "$CAMPAIGN", "host": "$(hostname)", "git_sha": "$(git -C "$REPO" rev-parse HEAD)",
 "started_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "python": "$PY", "stages": "$STAGES", "ci": "$CI",
 "node_a": $NODE_A, "node_b": $NODE_B, "threads": $THREADS, "budget_gib": $BUDGET_GIB,
 "sizes_a": "$SIZES_A", "canonical_a": "$CANON_A", "sizes_b": "$SIZES_B",
 "extra_a": "${EXTRA_A:-}", "extra_b": "${EXTRA_B:-}"}
JSON

for st in $STAGES; do
  case $st in
    A) launch A "$NODE_A" "$REPO/scripts/server/fe2s_exact_truncation.py" --ci "$CI" --run-dir "$CAMPAIGN/stage_A" \
         --sizes "$SIZES_A" --canonical-sizes "$CANON_A" --budget-gib "$BUDGET_GIB" --verify-energy ${EXTRA_A:-} ;;
    B) launch B "$NODE_B" "$REPO/scripts/server/fe2s_control_ladder.py" --run-dir "$CAMPAIGN/stage_B" \
         --sizes "$SIZES_B" --budget-gib "$BUDGET_GIB" ${EXTRA_B:-} ;;
  esac
done
sleep 5
for f in "$CAMPAIGN"/stage_*.pid; do kill -0 "$(cat "$f")" 2>/dev/null && echo "alive: $f" || echo "NOT RUNNING: $f"; done
echo "status: bash $REPO/scripts/server/status_2fe2s_product_space.sh $CAMPAIGN"
