import json

path = '/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/result.json'
with open(path) as f:
    d = json.load(f)

last = d['forward_stages'][-1]
sweeps = last['sweep_history'][-5:]

lines = [
    '# Weekend Certification & Decision Gate Report',
    '',
    f'- **Status**: {d.get("status")}',
    f'- **Strict Converged Flag**: {d.get("converged")}',
    f'- **Latest Variational Energy**: {d.get("latest_variational_energy"):.12f} Ha',
    f'- **Peak Memory (RSS)**: {d.get("peak_rss_bytes") / 1e9:.2f} GB',
    f'- **Total Wall Time**: {d.get("wall_time_s") / 60:.1f} minutes',
    '',
    '## Trailing Sweeps (M=1000)',
]

for s in sweeps:
    lines.append(f'  - Sweep {s["sweep_index"]}: E = {s["energy"]:.12f} Ha | dE = {s["delta_energy"]:.3e} Ha | DW = {s["discarded_weight"]:.3e}')

report_path = '/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/DECISION_GATE_REPORT.md'
with open(report_path, 'w') as f:
    f.write('\n'.join(lines))

print("Report updated successfully at:", report_path)
