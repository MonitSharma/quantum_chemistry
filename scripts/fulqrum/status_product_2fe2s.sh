#!/usr/bin/env bash
set -euo pipefail
ROOT=/home/hclau/quantum_chemistry
OUT=$ROOT/results/fulqrum_sqd_2fe2s
PIDFILE=$OUT/product.pid
if [[ -f $PIDFILE ]]; then
  PID=$(cat "$PIDFILE")
  if kill -0 "$PID" 2>/dev/null; then echo "product: running (PID $PID)"; else echo "product: not running (last PID $PID)"; fi
else
  echo "product: no PID file"
fi
LOG=$OUT/product.nohup.log
if [[ -f $LOG ]]; then
  echo "--- $LOG (last 20 lines) ---"
  tail -n 20 "$LOG"
fi
RESULT=$OUT/fulqrum_product_curve.json
if [[ -f $RESULT ]]; then
  echo "--- result state ---"
  /home/hclau/venvs/fulqrum_2fe2s/bin/python - "$RESULT" <<'PYJSON'
import json, sys
d=json.load(open(sys.argv[1]))
print("status:", d.get("status"))
for p in d.get("points", []):
 print("dimension={actual_product_dimension} ({alpha_strings}x{beta_strings}) E={energy_eh:.12f} Eh residual={eigenpair_residual_eh:.2e}".format(**p))
PYJSON
fi
