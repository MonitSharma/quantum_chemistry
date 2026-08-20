"""Fail-closed integrity validator for the provider-free B6 handoff."""
from __future__ import annotations
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
EXPECTED="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 errors=[]; warnings=[]; commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
 ham=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
 if not ham.exists() or sha(ham)!=EXPECTED: errors.append('canonical FCIDUMP hash mismatch')
 required=[ROOT/'results/qat_phase_b6_2fe2s/pre_server/benchmark_summary.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/dice_compression_screen_1k.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/matched_seed_harness.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/SERVER_HANDOFF.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/recovery_G32_K5000.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/recovery_G48_K2500.json',ROOT/'results/qat_phase_b6_2fe2s/pre_server/recovery_G64_K2500.json']
 for p in required:
  if not p.exists(): errors.append(f'missing {p.relative_to(ROOT)}')
 def load(p): return json.loads(p.read_text(encoding='utf-8'))
 if not errors:
  benchmark=load(required[0]); compression=load(required[1]); harness=load(required[2]); handoff=load(required[3]); recoveries=[load(p) for p in required[4:]]
  for name,payload in [('benchmark',benchmark),('compression',compression),('harness',harness),('handoff',handoff)]:
   for key in ('provider_calls','emulator_hqc','physical_hqc'):
    if payload.get(key,0)!=0: errors.append(f'{name}.{key} is nonzero')
  if not all(row.get('deterministic_match') for row in benchmark.get('candidate_generation',[])): errors.append('worker determinism failed')
  if set(row.get('candidate_id') for row in compression.get('results',[])) != {'dice_path_G32_L2_A0.2','dice_path_G48_L2_A0.2','dice_path_G64_L2_A0.2','dice_path_G96_L2_A0.2'}: errors.append('compression candidate set mismatch')
  if {row.get('arm') for row in harness.get('arms',[])} != {'corrected_dice_G128_L2_A0.2','canonical_G8_D32','MP2_denominator','ASCI_classical','matched_random','Dice_training_oracle'}: errors.append('matched arm set mismatch')
  if handoff.get('lucj',{}).get('server_candidate_allowed') is not False: errors.append('LUCJ was not quarantined')
  if handoff.get('launcher_default') != 'DRY_RUN=1': errors.append('server launcher is not dry-run by default')
  for recovery in recoveries:
   if recovery.get('provider_calls',0)!=0 or recovery.get('new_emulator_hqc',0)!=0 or recovery.get('new_physical_hqc',0)!=0: errors.append('recovery resource ledger is nonzero')
   if not str(recovery.get('status','')).startswith('LOCAL_ZERO_HQC_'): errors.append('recovery status is not local zero-HQC')
  for label,payload in [('benchmark',benchmark),('compression',compression),('harness',harness)]:
   recorded=payload.get('source_commit')
   if recorded:
    check=subprocess.run(['git','merge-base','--is-ancestor',recorded,commit],cwd=ROOT); 
    if check.returncode!=0: errors.append(f'{label} source commit is not an ancestor of current commit')
  warnings.extend([f'compression {r["candidate_id"]}: {r.get("status")}' for r in compression.get('results',[]) if r.get('status')!='COMPLETED'])
 payload={'schema_version':1,'status':'PASS' if not errors else 'FAIL','integrity_pass':not errors,'validated_commit':commit,'canonical_fcidump_sha256':sha(ham) if ham.exists() else None,'errors':errors,'warnings':warnings,'provider_calls':0,'emulator_hqc':0,'physical_hqc':0}
 out=ROOT/'results/qat_phase_b6_2fe2s/validation/pre_server_validation.json'; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf-8'); print(json.dumps(payload,indent=2)); return 0 if not errors else 1
if __name__=='__main__': raise SystemExit(main())
