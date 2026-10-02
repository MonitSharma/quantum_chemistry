"""Exact free syntax-checker quotes at the proposed per-replicate shot caps."""
from pathlib import Path
import json
import qnexus as qnx

root=Path(__file__).resolve().parents[2]
path=root/'results/2fe2s_zero_hqc_gate_20261001/costing/cost_report.json'
report=json.loads(path.read_text())
project=qnx.projects.get_or_create(name='2fe2s-spin-sqd-zero-hqc-20261001')
for row,shots in zip(report['candidates'],[590,330,228]):
    ref=qnx.hugr.get(id=row['program_ref'])
    cost,confidence=qnx.hugr.cost_confidence(programs=[ref],n_shots=[shots],project=project,system_name='Helios-1')[0]
    row['exact_budget_quote']={'shots_per_spin_per_replicate':shots,
        'per_spin_program_hqc':float(cost),'three_replicates_two_spins_hqc':6*float(cost),
        'confidence_percent':float(confidence)}
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'blocks':row['blocks'],**row['exact_budget_quote']}),flush=True)
