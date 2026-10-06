"""Validate sampled occupation convention against the retained MPS 1-RDM."""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
root=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=root/'results/2fe2s_zero_hqc_gate_20261001/production')
args=ap.parse_args();out=args.out.resolve()
manifest=json.loads((out/'sample_manifest.json').read_text())
if not manifest['source_unchanged']:raise RuntimeError('MPS source was changed')
order=np.array([3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15])
occupations=[]
for seed in manifest['seeds']:
    z=np.load(out/f'samples_{seed}.npz');joint=z['joint']
    if np.any([int(v).bit_count()!=15 for v in joint.ravel()]):raise RuntimeError('bad sector')
    occ=((joint[:,0,None]>>np.arange(20))&1)+((joint[:,1,None]>>np.arange(20))&1)
    occupations.append(occ)
occ=np.vstack(occupations)
rdm_path=root/'results/2fe2s_core_selection/rdm_cache.npz'
p1=np.load(rdm_path)['p1_site'];expected=np.empty(20);expected[order]=np.diag(p1)
mean=occ.mean(axis=0);stderr=occ.std(axis=0,ddof=1)/np.sqrt(len(occ))
error=np.abs(mean-expected);bounds=6*stderr+.003
passed=bool(np.all(error<=bounds))
result={'passed':passed,'joint_draws':len(occ),'empirical_canonical_occupations':mean.tolist(),
    'expected_canonical_occupations':expected.tolist(),'standard_errors':stderr.tolist(),
    'max_absolute_error':float(error.max()),'tolerance_rule':'6 standard errors plus 0.003',
    'rdm_sha256':hashlib.sha256(rdm_path.read_bytes()).hexdigest(),
    'sample_hashes':{f'samples_{seed}.npz':hashlib.sha256((out/f'samples_{seed}.npz').read_bytes()).hexdigest() for seed in manifest['seeds']},
    'provider_calls':0,'hqc_spent':0}
(out/'sample_validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
if not passed:raise RuntimeError('sample orbital convention differs from MPS RDM')
