#!/usr/bin/env bash
set -euo pipefail
cd /home/hclau/quantum_chemistry
OUT=results/2fe2s_zero_hqc_gate_20261002
for file in "$OUT/pipeline.pid" "$OUT/diagnostic/job.pid"; do
  if [[ -f "$file" ]]; then ps -p "$(cat "$file")" -o pid,pcpu,rss,etime,args || true; fi
done
.venv/bin/python - <<'PY'
import json
from pathlib import Path
p=Path('results/2fe2s_zero_hqc_gate_20261002')
for name in ['pipeline_status.json','diagnostic/toy.json','diagnostic/su2.json','diagnostic/sz.json','production/sample_validation.json','recovery/recovery_result.json']:
    path=p/name
    if not path.exists():continue
    d=json.loads(path.read_text()); print(name)
    if name.endswith('recovery_result.json'):
        print('status:',d['status'],'decision:',d.get('decision'))
        rows=[s for point in d['points'] for s in point['stages']]
        print('evaluated stages:',len(rows))
        if rows:print('best physical Rayleigh:',min(rows,key=lambda s:s['energy_eh']))
    elif name.endswith('su2.json'):print('original:',d['original'],'source unchanged:',d['source_unchanged'])
    else:print(json.dumps(d,indent=2))
PY
tail -5 "$OUT/diagnostic/nohup.log" || true
tail -5 "$OUT/pipeline.nohup.log" || true
