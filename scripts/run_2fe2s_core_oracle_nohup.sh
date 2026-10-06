#!/usr/bin/env bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
ROOT=results/2fe2s_core_oracle
mkdir -p "$ROOT"
if [[ -f "$ROOT/job.pid" ]] && kill -0 "$(cat "$ROOT/job.pid")" 2>/dev/null; then
  echo "Core oracle already running with PID $(cat "$ROOT/job.pid")"
  exit 1
fi
.venv/bin/python - <<'PY'
import hashlib, json
from pathlib import Path
root=Path(".")
fc=root/"results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
want="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
got=hashlib.sha256(fc.read_bytes()).hexdigest()
assert got==want, f"parent FCIDUMP hash mismatch: {got}"
for name in ("core10","core12"):
    m=json.loads((root/"results/2fe2s_core_oracle"/name/"core_manifest.json").read_text())
    assert m["status"]=="EQUIVALENCE_PASSED" and m["parent_fcidump_sha256"]==want
print("input hashes and frozen-core equivalence manifests verified")
PY
nohup numactl --physcpubind=0-35 --membind=0,1 env   OMP_NUM_THREADS=36 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1   NUMBA_NUM_THREADS=36 CORE_ORACLE_WORKERS=36 .venv/bin/python -u scripts/analysis/oracle_core_ceiling.py --all   >> "$ROOT/nohup.log" 2>&1 &
echo $! > "$ROOT/job.pid"
echo "Started oracle pipeline PID $(cat "$ROOT/job.pid")"
