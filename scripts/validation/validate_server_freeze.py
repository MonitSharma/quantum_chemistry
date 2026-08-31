"""Validate the immutable server-freeze handoff and write its audit record."""
from __future__ import annotations
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FCIDUMP=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
SAMPLES=ROOT/'results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz'
EXPECTED_FCIDUMP='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
EXPECTED_SAMPLE='dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--freeze-commit',required=True); args=ap.parse_args(); errors=[]; warnings=[]
 head=git('rev-parse','HEAD'); handoff=json.loads((ROOT/'results/qat_phase_b6_2fe2s/pre_server/SERVER_HANDOFF.json').read_text())
 if not subprocess.run(['git','cat-file','-e',f'{args.freeze_commit}^{{commit}}'],cwd=ROOT).returncode==0: errors.append('freeze commit is not an existing commit')
 if subprocess.run(['git','merge-base','--is-ancestor',args.freeze_commit,head],cwd=ROOT).returncode!=0: errors.append('freeze commit is not an ancestor of current checkout')
 if handoff.get('server_freeze_commit')!=args.freeze_commit: errors.append('handoff server_freeze_commit mismatch')
 if args.freeze_commit not in ' '.join(handoff.get('exact_checkout',[])): errors.append('exact checkout instructions omit freeze SHA')
 if sha(FCIDUMP)!=EXPECTED_FCIDUMP: errors.append('FCIDUMP hash mismatch')
 if sha(SAMPLES)!=EXPECTED_SAMPLE: errors.append('G128 sample archive hash mismatch')
 launcher=(ROOT/'scripts/qat_phase_b6/run_server_campaign.sh').read_text()
 for token in ('STAGE="${STAGE:-S0}"','--samples "$ROOT/results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz"','--candidate dice_path_G128_L2_A0.2','--anchor-size 500','--batch-size 1000','--coefficient-core 1000','--method EN_TOP_B'):
  if token not in launcher: errors.append(f'launcher missing {token}')
 if 'for k in 10000 25000 50000' in launcher: errors.append('unconditional K loop remains')
 for stage,gate in [('S1_K10000','S0_PASS.json'),('S1_K25000','S1_K10000_GO.json'),('S1_K50000','S1_K25000_GO.json')]:
  if gate not in launcher: errors.append(f'{stage} gate missing')
 ledger=handoff.get('zero_resource_ledger',{})
 if any(int(ledger.get(k,0))!=0 for k in ('provider_calls','emulator_hqc','physical_hqc')): errors.append('zero-resource ledger nonzero')
 if handoff.get('lucj',{}).get('server_candidate_allowed') is not False: errors.append('LUCJ not quarantined')
 payload={'schema_version':1,'status':'PASS' if not errors else 'FAIL','server_freeze_commit':args.freeze_commit,'validated_head':head,'branch':git('branch','--show-current'),'canonical_fcidump_sha256':sha(FCIDUMP),'g128_sample_archive_sha256':sha(SAMPLES),'errors':errors,'warnings':warnings,'provider_calls':0,'emulator_hqc':0,'physical_hqc':0}
 out=ROOT/'results/qat_phase_b6_2fe2s/validation/pre_server_validation.json'; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n'); print(json.dumps(payload,indent=2)); return 0 if not errors else 1
if __name__=='__main__': raise SystemExit(main())
