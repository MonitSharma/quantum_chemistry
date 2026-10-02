"""Detached zero-HQC pipeline: diagnostics -> validated samples -> recovery."""
from __future__ import annotations
import argparse,json,os,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--diagnostic-pid',type=int,required=True)
    ap.add_argument('--out',default='results/2fe2s_zero_hqc_gate_20261002')
    args=ap.parse_args();out=(ROOT/args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    status={'status':'running','stage':'waiting_for_diagnostics','pid':os.getpid(),
            'started_unix':time.time(),'provider_calls':0,'hqc_spent':0}
    def save():
        tmp=out/'pipeline_status.tmp';tmp.write_text(json.dumps(status,indent=2)+'\n');tmp.replace(out/'pipeline_status.json')
    def run(name,script,*extra):
        status.update(stage=name);save();print('Starting',name,flush=True)
        subprocess.run([sys.executable,'-u',str(ROOT/'scripts/validation'/script),*map(str,extra)],
                       cwd=ROOT,check=True,timeout=10*3600)
    save()
    try:
        deadline=time.time()+6*3600
        while True:
            try:os.kill(args.diagnostic_pid,0)
            except ProcessLookupError:break
            if time.time()>deadline:raise TimeoutError('diagnostics exceeded six hours')
            time.sleep(10)
        diag=out/'diagnostic'
        toy=json.loads((diag/'toy.json').read_text());su2=json.loads((diag/'su2.json').read_text());sz=json.loads((diag/'sz.json').read_text())
        import numpy as np
        order=np.array([3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15])
        expected=np.diag(np.load(ROOT/'results/2fe2s_core_selection/rdm_cache.npz')['p1_site'])
        certificate=json.loads((ROOT/'results/2fe2s_dmrg_m2000_production/replay_certification.json').read_text())
        source=su2['original']
        reference_ok=abs(source['energy_eh']-certificate['checkpoints']['KET_BEST']['replayed_energy_eh'])<1e-8 and abs(source['norm']-1)<1e-8 and np.max(abs(np.array(source['occupations_site'])-expected))<1e-7
        if not (toy['passed'] and su2['source_unchanged'] and reference_ok and sz['state_parity_passed'] and sz['sampling_passed']):
            raise RuntimeError('diagnostic gate did not pass; no production sampling or solve launched')
        run('production_sampling','run_2fe2s_zero_hqc_gate.py','--out',out/'production',
            '--shots',4096,'--prefixes',228,330,590,'--threads',8,'--sample-only')
        run('production_validation','validate_2fe2s_gate_samples.py','--out',out/'production')
        run('cost_matched_recovery','run_2fe2s_bounded_recovery.py','--samples',out/'production',
            '--out',out/'recovery','--threads',8,'--prefixes',228,330,590,'--half-cap',1400)
        status.update(status='complete',stage='complete',finished_unix=time.time());save()
    except Exception as exc:
        status.update(status='failed',error=f'{type(exc).__name__}: {exc}',finished_unix=time.time());save()
        traceback.print_exc();raise

if __name__=='__main__':main()
