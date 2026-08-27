#!/usr/bin/env bash
set -u
ROOT=/home/hclau/quantum_chem/quantinuum-challenge-exec
OUT="$ROOT/results/residual_phase2/2fe_orbopt/primary"
cd "$ROOT"
while [[ ! -f "$OUT/result.json" ]]; do sleep 20; done
export PYTHONPATH="$ROOT"
VENV=/home/hclau/quantum_chem/weekend_budget_sqd/.venv/bin/python
"$VENV" -u scripts/full_trimci_coo/certify_fcidump_case.py --output-dir "$OUT" > "$OUT/replay.log" 2>&1
"$VENV" -u scripts/full_trimci_coo/strict_redial.py --output-dir "$OUT" --label 2fe_phase0_orbopt_primary > "$OUT/strict.log" 2>&1
touch "$OUT/POSTPROCESS_COMPLETE"
