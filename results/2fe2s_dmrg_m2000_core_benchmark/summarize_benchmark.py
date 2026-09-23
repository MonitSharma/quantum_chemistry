#!/usr/bin/env python3
import csv,json,re,sys
from pathlib import Path
B=Path(__file__).resolve().parent
rows=[]; records={}
for cores in (18,36):
    d=json.loads((B/f'run_{cores}core.json').read_text())
    if d['status']!='complete' or len(d['sweeps'])!=2: raise SystemExit(f'{cores}-core run incomplete')
    log=(B/f'run_{cores}core.log').read_text()
    dirs=re.findall(r'Direction\s*=\s*(forward|backward)',log)
    if len(dirs)>=2:
        for rec,direction in zip(d['sweeps'],dirs[-2:]): rec['block2_direction']=direction
    d['observed_sweep_directions']=dirs[-2:]
    tfile=(B/f'time_{cores}core.txt').read_text()
    m=re.search(r'Maximum resident set size \(kbytes\):\s*(\d+)',tfile)
    d['peak_rss_kib']=int(m.group(1)) if m else None
    d['peak_rss_gib']=d['peak_rss_kib']/1024**2 if m else None
    d['mean_dmrg_seconds_per_sweep']=sum(x['dmrg_wall_time_s'] for x in d['sweeps'])/2
    d['mean_end_to_end_seconds_per_sweep']=sum(x['sweep_end_to_end_s'] for x in d['sweeps'])/2
    d['sweeps_wall_s']=sum(x['dmrg_wall_time_s'] for x in d['sweeps'])
    records[str(cores)]=d
    for s in d['sweeps']:
        rows.append({'cores':cores,'numa_nodes':','.join(map(str,d['numa_nodes'])),'cpu_ids':d['cpu_ids'],
          'source_state_hash':d['source_state_hash'],'sweep':s['sweep'],'direction':s.get('block2_direction'),
          'target_M':2000,'starting_direct_energy_eh':d['starting_direct_energy_eh'],
          'dmrg_seconds':s['dmrg_wall_time_s'],'energy_eval_seconds':s['direct_energy_eval_wall_time_s'],
          'end_to_end_seconds':s['sweep_end_to_end_s'],'ritz_energy_eh':s['ritz_energy_eh'],
          'direct_mps_energy_eh':s['direct_persisted_mps_energy_eh'],'discarded_weight':s['discarded_weight'],
          'norm':s['norm'],'peak_rss_gib':d['peak_rss_gib'],'scratch_gib':d['scratch_bytes_after_gib']})
if records['18']['source_state_hash']!=records['36']['source_state_hash']: raise SystemExit('The two runs used different source MPS state hashes')
if abs(records['18']['starting_direct_energy_eh']-records['36']['starting_direct_energy_eh'])>1e-8: raise SystemExit('Starting energies differ')
mean18=records['18']['mean_dmrg_seconds_per_sweep']; mean36=records['36']['mean_dmrg_seconds_per_sweep']
speedup=(mean18-mean36)/mean18*100
summary={'status':'complete','source_state_hash':records['18']['source_state_hash'],'target_M':2000,
 'sweeps_per_configuration':2,'mean_dmrg_seconds_per_sweep':{'18':mean18,'36':mean36},
 'mean_end_to_end_seconds_per_sweep':{'18':records['18']['mean_end_to_end_seconds_per_sweep'],'36':records['36']['mean_end_to_end_seconds_per_sweep']},
 'speedup_36_vs_18_percent':speedup,'peak_rss_gib':{'18':records['18']['peak_rss_gib'],'36':records['36']['peak_rss_gib']},
 'starting_energy_eh':records['18']['starting_direct_energy_eh'],'numerical_consistency':{
 'sweep1_ritz_abs_difference_eh':abs(records['18']['sweeps'][0]['ritz_energy_eh']-records['36']['sweeps'][0]['ritz_energy_eh']),
 'sweep2_ritz_abs_difference_eh':abs(records['18']['sweeps'][1]['ritz_energy_eh']-records['36']['sweeps'][1]['ritz_energy_eh']),
 'sweep1_direct_abs_difference_eh':abs(records['18']['sweeps'][0]['direct_persisted_mps_energy_eh']-records['36']['sweeps'][0]['direct_persisted_mps_energy_eh']),
 'sweep2_direct_abs_difference_eh':abs(records['18']['sweeps'][1]['direct_persisted_mps_energy_eh']-records['36']['sweeps'][1]['direct_persisted_mps_energy_eh'])},
 'runs':records,'recommendation':'pending measured scaling review'}
(B/'benchmark.json').write_text(json.dumps(summary,indent=2)+'\n')
with (B/'benchmark.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(json.dumps({k:summary[k] for k in ('mean_dmrg_seconds_per_sweep','speedup_36_vs_18_percent','peak_rss_gib','numerical_consistency')},indent=2))
