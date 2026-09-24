#!/usr/bin/env bash
set -Eeuo pipefail
REPO=/home/hclau/quantum_chemistry
RUN="$REPO/results/2fe2s_davidson_issue239_reproduction"
REF=/home/hclau/quantum_chem/reference/2fe2s-variational-benchmark
PY="$REPO/.venv-2fe2s-davidson-repro/bin/python"
FCIDUMP="$REPO/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
EXPECTED=bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
REF_COMMIT=22c3ff682752f49159d8c1a9bc305507857ec20c
cd "$REPO"
[[ "$(git branch --show-current)" == 2fe2s ]] || { echo "wrong branch" >&2; exit 10; }
[[ "$(sha256sum "$FCIDUMP" | awk '{print $1}')" == "$EXPECTED" ]] || { echo "FCIDUMP hash mismatch" >&2; exit 11; }
[[ "$(git -C "$REF" rev-parse HEAD)" == "$REF_COMMIT" ]] || { echo "reference checkout mismatch" >&2; exit 12; }
[[ -x "$PY" ]] || { echo "dedicated pinned environment missing" >&2; exit 13; }
mkdir -p "$RUN"/{phase_A/{A,B1,B2,C},phase_B,verification,logs,scratch}
exec 9>"$RUN/.phase_a.lock"
flock -n 9 || { echo "Phase A already active" >&2; exit 14; }
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64 OPENBLAS_NUM_THREADS=64 NUMEXPR_NUM_THREADS=64 PYSCF_MAX_MEMORY=450000
export EXPECTED_FCIDUMP_SHA256="$EXPECTED"
printf '%s\n' "phase_a_started=$(date -Is)" "repo_commit=$(git rev-parse HEAD)" "fcidump=$FCIDUMP" "fcidump_sha256=$EXPECTED" "threads=64" "PYSCF_MAX_MEMORY=450000" "cpu_affinity=$(taskset -pc $$ 2>&1)" "numa=$(numactl --show 2>&1 | tr '\n' ';')" > "$RUN/current_stage.txt"
run_continuation() {
  local label="$1" maxcycle="$2" checkpoint_every="$3" input="$4"
  local basedir="$RUN/phase_A/$label" prev latest completed left out
  local attempt="$basedir/attempt_001"
  mkdir -p "$basedir"
  if [[ -f "$basedir/complete.json" ]]; then return; fi
  if [[ -e "$attempt" ]]; then
    prev="$attempt"
    while [[ -d "$basedir/attempt_$(printf '%03d' $((10#${attempt##*_}+1)))" ]]; do attempt="$basedir/attempt_$(printf '%03d' $((10#${attempt##*_}+1)))"; prev="$attempt"; done
    if [[ -f "$prev/continuation_result.json" ]]; then
      cp "$prev/continuation_result.json" "$basedir/complete.json"; return
    elif [[ -f "$prev/fci_ritz_result.json" ]]; then
      input="$prev/fci_ritz_vector.npy"; completed="$maxcycle"
    else
      latest="$prev/latest_checkpoint.npy"
      if [[ -f "$latest" ]]; then
        input="$latest"
        completed=$(wc -l < "$prev/continuation_trajectory.jsonl" 2>/dev/null || echo 0)
      elif [[ -f "$prev/initial_diagnostics.json" ]]; then
        input=$(python3 - "$prev/initial_diagnostics.json" <<'PYINNER'
import json,sys
print(json.load(open(sys.argv[1]))["initial_vector_path"])
PYINNER
)
        completed=0
      else
        echo "no recoverable checkpoint or saved stage input for $label" >&2
        return 20
      fi
    fi
    left=$((maxcycle-completed)); (( left > 0 )) || left=1
    attempt="$basedir/attempt_$(printf '%03d' $((10#${prev##*_}+1)))"
    maxcycle="$left"
  fi
  mkdir -p "$attempt"
  echo "stage=$label attempt=$attempt input=$input" > "$RUN/current_stage.txt"
  date -Is > "$attempt/stage_started_at.txt"
  FCI_MAX_CYCLE="$maxcycle" FCI_MAX_SPACE=64 FCI_ENERGY_TOL=1e-13 FCI_RESIDUAL_TOL=1e-8 FCI_CHECKPOINT_EVERY="$checkpoint_every" \
    /usr/bin/time -v -a -o "$attempt/resource_usage.txt" "$PY" "$REF/code/continue_fci_checkpointed.py" "$FCIDUMP" "$input" "$attempt"
  date -Is > "$attempt/stage_ended_at.txt"
  python3 - "$attempt/continuation_result.json" "$basedir/complete.json" <<'PY'
import json,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]); obj=json.loads(src.read_text()); dst.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
PY
}
# A: deterministic default PySCF seed; local callback adds durable cycle checkpoints only.
if [[ ! -f "$RUN/phase_A/A/fci_ritz_result.json" ]]; then
  echo "stage=A" > "$RUN/current_stage.txt"
  date -Is > "$RUN/phase_A/A/stage_started_at.txt"
  FCI_MAX_CYCLE=110 FCI_MAX_SPACE=14 /usr/bin/time -v -a -o "$RUN/phase_A/A/resource_usage.txt" "$PY" "$REPO/scripts/davidson_phase_a_initialize.py" "$FCIDUMP" "$RUN/phase_A/A"
  date -Is > "$RUN/phase_A/A/stage_ended_at.txt"
fi
input="$RUN/phase_A/A/fci_ritz_vector.npy"
run_continuation B1 2 1 "$input"
input=$(find "$RUN/phase_A/B1" -name fci_ritz_vector.npy -type f -print | sort | tail -1)
run_continuation B2 16 8 "$input"
input=$(find "$RUN/phase_A/B2" -name fci_ritz_vector.npy -type f -print | sort | tail -1)
run_continuation C 160 8 "$input"
input=$(find "$RUN/phase_A/C" -name fci_ritz_vector.npy -type f -print | sort | tail -1)
echo "stage=verification vector=$input" > "$RUN/current_stage.txt"
"$PY" "$REF/code/verify_publication_state.py" "$FCIDUMP" "$input" "$RUN/verification/publication_state_verification.json"
python3 "$REPO/scripts/summarize_2fe2s_davidson_issue239.py" "$RUN"
echo "stage=PHASE_A_COMPLETE" > "$RUN/current_stage.txt"
python3 - "$RUN/execution_manifest.json" "$RUN/verification/publication_state_verification.json" <<'PYFINAL'
import json,sys,datetime
from pathlib import Path
p=Path(sys.argv[1]); d=json.loads(p.read_text()); d.update(status="PHASE_A_COMPLETE",phase_A_completed=True,phase_B_launched=False,phase_A_completed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),verification_path=sys.argv[2]); p.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
PYFINAL
