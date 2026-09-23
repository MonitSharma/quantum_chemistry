#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=/home/hclau/quantum_chemistry
B="$ROOT/results/2fe2s_dmrg_m2000_core_benchmark"
M1="$ROOT/results/2fe2s_dmrg_m1000_production"
cd "$ROOT"
[[ $(git branch --show-current) == 2fe2s ]] || { echo 'Wrong branch' >&2; exit 2; }
[[ $(sha256sum "$ROOT/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump" | cut -d' ' -f1) == bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7 ]] || { echo 'FCIDUMP hash mismatch' >&2; exit 3; }
"$ROOT/.venv/bin/python" - "$M1/m1000_replay_certification.json" <<'PY'
import json,sys
if not json.load(open(sys.argv[1])).get('all_passed'): raise SystemExit('Both M=1000 replays must pass')
PY
SRC="$M1/scratch_refinement"
test -f "$SRC/KET_BEST-mps_info.bin"
# Create each clone only if its run has not started; never replace existing state/output.
for spec in '18 scratch_18core run_18core.json' '36 scratch_36core run_36core.json'; do
  read -r cores scratch result <<< "$spec"
  if [[ ! -e "$B/$scratch" && ! -e "$B/$result" ]]; then mkdir "$B/$scratch"; cp -a "$SRC/." "$B/$scratch/"; fi
  [[ -d "$B/$scratch" ]] || { echo "Missing clone $scratch" >&2; exit 4; }
done
"$ROOT/.venv/bin/python" - "$SRC" "$B/scratch_18core" "$B/scratch_36core" "$B/source_state_hashes.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
def digest(d):
 d=Path(d); fs=sorted(d.glob('F.MPS.KET_BEST.*'))+sorted(d.glob('F.MPS.INFO.KET_BEST.*'))+[d/'KET_BEST-mps_info.bin']; h=hashlib.sha256()
 for p in fs:
  if not p.is_file(): raise SystemExit(f'Missing source checkpoint file {p}')
  h.update(p.name.encode()); h.update(p.read_bytes())
 return h.hexdigest()
vals=[digest(p) for p in sys.argv[1:4]]
p=Path(sys.argv[4]); run18=Path(sys.argv[2]).parent/'run_18core.json'
if run18.exists():
 r=json.loads(run18.read_text())
 if r.get('status')!='complete' or len(r.get('sweeps',[]))!=2 or r.get('source_state_hash')!=vals[0]: raise SystemExit('Existing 18-core run is incomplete or has wrong seed')
 if vals[0]!=vals[2]: raise SystemExit('36-core clone no longer matches the original KET_BEST seed')
else:
 if len(set(vals))!=1: raise SystemExit('KET_BEST source/clones are not byte-identical')
data={'source':sys.argv[1],'clone_18':sys.argv[2],'clone_36':sys.argv[3],'checkpoint_tag':'KET_BEST','fingerprints':[vals[0],vals[0],vals[2]],'byte_identical_at_initial_launch':True}
if p.exists() and json.loads(p.read_text()).get('fingerprints',[])[0]!=vals[0]: raise SystemExit('Existing MPS fingerprint manifest differs')
if not p.exists(): p.write_text(json.dumps(data,indent=2)+'\n')
PY
# Existing completed 18-core results are verified and reused; partial runs are never silently overwritten.
if [[ -e "$B/run_18core.json" ]]; then
  "$ROOT/.venv/bin/python" - "$B/run_18core.json" "$B/source_state_hashes.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1])); m=json.load(open(sys.argv[2]))
if r.get('status')!='complete' or len(r.get('sweeps',[]))!=2 or r.get('source_state_hash')!=m['fingerprints'][0]: raise SystemExit('Existing 18-core run is incomplete or has wrong seed')
PY
  echo '18-core pair already completed; reusing its records.'
else
  export OMP_NUM_THREADS=18 OMP_PROC_BIND=close OMP_PLACES=cores MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
  numactl --physcpubind=0-17 --membind=0 /usr/bin/time -v -o "$B/time_18core.txt" "$ROOT/.venv/bin/python" -u "$B/run_one_benchmark.py" 18 "$B/scratch_18core" "$B/run_18core.json" > "$B/run_18core.log" 2>&1
fi
if [[ -e "$B/run_36core.json" ]]; then echo 'Refusing to overwrite existing 36-core result' >&2; exit 5; fi
export OMP_NUM_THREADS=36 OMP_PROC_BIND=close OMP_PLACES=cores MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
numactl --physcpubind=0-35 --membind=0,1 /usr/bin/time -v -o "$B/time_36core.txt" "$ROOT/.venv/bin/python" -u "$B/run_one_benchmark.py" 36 "$B/scratch_36core" "$B/run_36core.json" > "$B/run_36core.log" 2>&1
"$ROOT/.venv/bin/python" "$B/summarize_benchmark.py" > "$B/summary_stdout.txt"
"$ROOT/.venv/bin/python" - "$B" <<'PY'
import json,sys
from pathlib import Path
B=Path(sys.argv[1]); p=B/'benchmark.json'; x=json.loads(p.read_text()); speed=x['speedup_36_vs_18_percent']
x['recommendation']='36 cores' if speed>=30 else '18 cores'
x['recommendation_reason']=f'Measured speedup {speed:.1f}% versus doubling physical cores; use a 30% wall-time threshold for this short benchmark.'
p.write_text(json.dumps(x,indent=2)+'\n')
lines=['# M=2000 CPU scaling results','', '| Cores | NUMA | mean DMRG s/sweep | mean end-to-end s/sweep | peak RSS GiB |','|---:|:---|---:|---:|---:|']
for c in ('18','36'):
 d=x['runs'][c]; lines.append(f"| {c} | {','.join(map(str,d['numa_nodes']))} | {d['mean_dmrg_seconds_per_sweep']:.2f} | {d['mean_end_to_end_seconds_per_sweep']:.2f} | {d['peak_rss_gib']:.2f} |")
lines += ['',f'36-core speedup versus 18 cores: **{speed:.1f}%**.',f"Recommendation for eventual M=2000 production: **{x['recommendation']}**. {x['recommendation_reason']}",'','Numerical comparisons (absolute differences between corresponding runs):']
for k,v in x['numerical_consistency'].items(): lines.append(f'- {k}: {v:.3e} Eh')
lines += ['', 'Two-sweep timing benchmark only; not an M=2000 production or convergence run.','']
(B/'REPORT.md').write_text('\n'.join(lines)); (B/'status.txt').write_text('benchmark_complete\n')
PY
