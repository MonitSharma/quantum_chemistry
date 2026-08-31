"""Inventory the frozen B7 evidence used by B8, with content hashes."""
from __future__ import annotations
import hashlib, json, platform, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FILES=[
 'results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000.json',
 'results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json',
 'results/qat_phase_b7_2fe2s/b6_reference/k25/s1_g128_k25000.json',
 'results/qat_phase_b7_2fe2s/b6_reference/k25/s1_g128_k25000_determinants.json',
 'results/qat_phase_b7_2fe2s/controls/C4_ASCI_CIPSI.json',
 'results/qat_phase_b7_2fe2s/controls/C4_ASCI_CIPSI.npz',
 'results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0.json',
 'results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0_determinants.json',
 'results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.json',
 'results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.npz',
 'results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0.json',
 'results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json',
 'results/qat_phase_b7_2fe2s/analysis/C5_G128_OVERLAP.json',
 'results/qat_phase_b7_2fe2s/analysis/B7_FINAL_DECISION.json',
 'results/qat_phase_b7_2fe2s/c5/B7_C5_STOPPING_RULE.json',
]
def sha(p):
 h=hashlib.sha256();
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
def main():
 rows=[]
 for rel in FILES:
  p=ROOT/rel
  item={'path':rel,'exists':p.is_file()}
  if p.is_file():
   item['sha256']=sha(p); item['bytes']=p.stat().st_size
   if p.suffix=='.json':
    data=json.loads(p.read_text(encoding='utf-8')); item['schema_version']=data.get('schema_version'); item['status']=data.get('status'); item['keys']=sorted(data.keys())
    if 'iteration_metrics' in data: item['iteration_count']=len(data['iteration_metrics'])
    if 'records' in data: item['record_count']=len(data['records'])
  rows.append(item)
 out=ROOT/'results/qat_phase_b8_2fe2s/B8_DATA_INVENTORY.json'; out.parent.mkdir(parents=True,exist_ok=True)
 payload={'schema_version':1,'status':'B8_DATA_INVENTORY_FROZEN','b7_closeout_commit':'57cb13b8f36a60fdd93a31c7a4db52c5b297acfa','system':'2fe_2s_30e_20o','canonical_fcidump_sha256':'bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7','canonical_integrals_npz_sha256':'60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba','artifacts':rows,'coefficient_vectors_stored':False,'reconstruction_policy':'reconstruct coefficients by variational diagonalization of frozen determinant manifests only; do not rerun original campaigns','provider_calls':0,'emulator_hqc':0,'physical_hqc':0,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'environment':{'python':platform.python_version()}}
 out.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 print(json.dumps({'status':payload['status'],'missing':[x['path'] for x in rows if not x['exists']],'output':str(out.relative_to(ROOT))},indent=2))
if __name__=='__main__': main()
