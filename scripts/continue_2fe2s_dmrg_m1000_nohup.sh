#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=/home/hclau/quantum_chemistry
D="$ROOT/results/2fe2s_dmrg_m1000_production"
cd "$ROOT"
if [[ -e "$D/refinement_history.json" || -e "$D/scratch_refinement" || -e "$D/replay_scratch" || -e "$D/workflow_complete.json" ]]; then echo "Refusing to overwrite existing continuation outputs" >&2; exit 2; fi
[[ $(git branch --show-current) == 2fe2s ]] || { echo "Expected branch 2fe2s" >&2; exit 4; }
[[ $(sha256sum "$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump" | cut -d' ' -f1) == bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7 ]] || { echo "FCIDUMP hash mismatch" >&2; exit 5; }
cp -a "$D/scratch" "$D/scratch_refinement"
export OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
{
 echo "refinement_started_utc=$(date -u +%FT%TZ)"; echo "hostname=$(hostname -f) git_branch=$(git branch --show-current) git_sha=$(git rev-parse HEAD)"
 echo "OMP_NUM_THREADS=$OMP_NUM_THREADS OMP_PROC_BIND=$OMP_PROC_BIND OMP_PLACES=$OMP_PLACES"
 echo "MKL_NUM_THREADS=$MKL_NUM_THREADS OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS BLIS_NUM_THREADS=$BLIS_NUM_THREADS VECLIB_MAXIMUM_THREADS=$VECLIB_MAXIMUM_THREADS NUMEXPR_NUM_THREADS=$NUMEXPR_NUM_THREADS"
 echo "numactl_binding=--physcpubind=0-17 --membind=0"; free -h; numactl --hardware; df -h "$ROOT"
} > "$D/refinement_environment.txt" 2>&1
if numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o "$D/refinement_time.txt" "$ROOT/.venv/bin/python" -u "$D/refine_m1000_checkpoint.py" > "$D/refinement_stdout.log" 2>&1; then :; else rc=$?; echo "refinement_failed_exit=$rc at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"; exit "$rc"; fi
cp -a "$D/scratch_refinement" "$D/replay_scratch"
if numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o "$D/replay_time.txt" "$ROOT/.venv/bin/python" -u "$D/replay_verify.py" > "$D/replay_stdout.log" 2>&1; then :; else rc=$?; echo "independent_replay_failed_exit=$rc at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"; exit "$rc"; fi
python3 - "$D" <<'PY'
import json,sys,time
from pathlib import Path
d=Path(sys.argv[1]); p=json.loads((d/'production_summary.json').read_text()); r=json.loads((d/'replay_verification.json').read_text())
p['replay_verification']=r; p['replay_passed']=r['passed']; (d/'production_summary.json').write_text(json.dumps(p,indent=2)+'\n')
x={'status':'complete' if p['converged'] and r['passed'] else 'failed','final_checkpoint_expectation_eh':p['final_checkpoint_expectation_eh'],'best_checkpoint_expectation_eh':p['best_checkpoint_expectation_eh'],'replay_verification':r,'final_checkpoint':p['mps_location'],'best_checkpoint':p['best_mps_location'],'finished_unix':time.time()}
(d/'workflow_complete.json').write_text(json.dumps(x,indent=2)+'\n')
PY
echo "refinement_and_replay_complete at $(date -u +%FT%TZ)" >> "$D/workflow_status.txt"
