#!/usr/bin/env bash
set -u
ROOT=/home/hclau/quantum_chem/quantinuum-challenge-exec
cd "$ROOT"
OUT=results/overnight/n2_3-00
while [[ ! -f "$OUT/run/result.json" ]]; do
  sleep 30
done
export PYTHONPATH="$ROOT"
export OMP_NUM_THREADS=18 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
/home/hclau/quantum_chem/weekend_budget_sqd/.venv/bin/python -u \
  scripts/full_trimci_coo/strict_redial.py \
  --output-dir "$OUT/run" --label n2_3-00_k1k_overnight \
  > "$OUT/strict.log" 2>&1
A=/home/hclau/quantum_chem/archives/overnight_completed_20260826
tar -czf "$A/n2_3-00_completed.tar.gz" -C "$ROOT" "$OUT"
sha256sum "$A/n2_3-00_completed.tar.gz" > "$A/n2_3-00_completed.tar.gz.sha256"
tar -tzf "$A/n2_3-00_completed.tar.gz" >/dev/null
touch "$OUT/POSTPROCESS_COMPLETE"
