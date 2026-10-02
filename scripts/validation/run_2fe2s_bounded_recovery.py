"""Budget-matched MPS sampling + two bounded selected-CI expansions.

This is a classical ceiling/feasibility experiment, not quantum execution.
Selection thresholds are adapted only to the fixed support resource limit.
"""
from __future__ import annotations
import argparse, importlib.util, json, time
from pathlib import Path
import numpy as np

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--samples',required=True)
    ap.add_argument('--out',required=True);ap.add_argument('--threads',type=int,default=8)
    ap.add_argument('--seeds',type=int,nargs='+',default=[20261001,20261002,20261003])
    ap.add_argument('--prefixes',type=int,nargs='+',default=[228,330,590])
    ap.add_argument('--half-cap',type=int,default=1400);args=ap.parse_args()
    root=Path(__file__).resolve().parents[2]
    from pyscf import lib,ao2mo,fci
    from pyscf.fci import selected_ci
    from pyscf.tools import fcidump
    import hashlib
    lib.num_threads(args.threads)
    samples=Path(args.samples);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    validation=json.loads((samples/'sample_validation.json').read_text())
    if not validation.get('passed'):raise RuntimeError('sample validation must pass before solving')
    for name,expected in validation['sample_hashes'].items():
        if hashlib.sha256((samples/name).read_bytes()).hexdigest()!=expected:
            raise RuntimeError('sample hash differs from validation')
    fc=root/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    if hashlib.sha256(fc.read_bytes()).hexdigest()!='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7':raise RuntimeError('Hamiltonian mismatch')
    data=fcidump.read(str(fc),verbose=False);h1,eri,ecore=data['H1'],data['H2'],data['ECORE']
    eri4=ao2mo.restore(1,eri,20);pairmax=np.abs(eri4.reshape(400,-1)).max(axis=1).reshape(20,20)
    target=-116.6046821
    report={'status':'running','target_eh':target,'margin_target_eh':target-.0002,
        'method':'independent ideal MPS spin streams, common spin support, two monotone classical SCI expansions',
        'settings':{'half_cap':args.half_cap,'growth_per_iteration':256,'recovery_iterations':2,
                    'spin_penalty_shift':.5,'target_spin_square':0,'max_cycle':500,'max_space':48,
                    'tol_residual':1e-8,'hf_inclusion':True,
                    'threshold_grid':[.1,.05,.02,.01,.005,.002,.001,.0005,.0002,.0001]},
        'provider_calls':0,'hqc_spent':0,'points':[]}
    path=out/'recovery_result.json'
    def save():
        tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(report,indent=2)+'\n');tmp.replace(path)
    save()
    # Same recovery without MPS samples makes the classical initialization visible.
    cases=[('HF_ONLY',None,0)]+[(str(seed),seed,n) for seed in args.seeds for n in args.prefixes]
    for label,seed,n in cases:
        if seed is None:strings=np.array([(1<<15)-1],dtype=np.int64)
        else:
            z=np.load(samples/f'samples_{seed}.npz')
            strings=np.unique(np.concatenate((z['alpha'][:n],z['beta'][:n],[(1<<15)-1])))
        point={'seed':seed,'shots_per_spin':n,'stages':[],'status':'running'}
        report['points'].append(point);save()
        solver=fci.addons.fix_spin_(selected_ci.SelectedCI(),shift=.5,ss=0)
        solver.max_memory=48000;solver.max_space=48
        previous=None;previous_strings=None
        for iteration in range(3):
            t=time.perf_counter()
            if previous is not None:
                initial=np.zeros((len(strings),len(strings)))
                idx=np.searchsorted(strings,previous_strings)
                initial[np.ix_(idx,idx)]=previous
                initial=selected_ci._as_SCIvector(initial,(strings,strings))
            else:initial=None
            energy,ci=selected_ci.kernel_fixed_space(solver,h1,eri,20,(15,15),(strings,strings),
                ci0=initial,tol=1e-10,tol_residual=1e-8,max_cycle=500,max_space=48,max_memory=48000,ecore=ecore,verbose=4)
            h2=fci.direct_spin1.absorb_h1e(h1,eri,20,(15,15),.5)
            hc=selected_ci.contract_2e(h2,ci,20,(15,15));norm=float(np.vdot(ci,ci).real)
            rayleigh=float(np.vdot(ci,hc).real/norm+ecore)
            residual=float(np.linalg.norm(hc-(rayleigh-ecore)*ci)/np.sqrt(norm))
            s2=float(solver.spin_square(ci,20,(15,15))[0]/norm)
            penalty_hc=solver.contract_2e(h2,ci,20,(15,15))
            penalty_residual=float(np.linalg.norm(penalty_hc-(float(energy)-ecore)*ci)/np.sqrt(norm))
            stage={'iteration':iteration,'half_strings':len(strings),'product_dimension':len(strings)**2,
                'energy_eh':rayleigh,'projected_residual_eh':residual,'spin_square':s2,
                'penalized_eigenvalue_eh':float(energy),'penalized_solver_residual_eh':penalty_residual,
                'solver_converged':bool(solver.converged),
                'gap_to_hi_vqe_mha':(rayleigh-target)*1000,'seconds':time.perf_counter()-t,
                'passes_energy_and_residual':bool(rayleigh<target-.0002 and residual<1e-7 and penalty_residual<1e-7 and solver.converged),
                'passes_singlet_check':bool(abs(s2)<1e-5)}
            point['stages'].append(stage);save();print(json.dumps({'label':label,'shots':n,**stage}),flush=True)
            np.savez_compressed(out/f'ci_{label}_{n}_iter{iteration}.npz',coefficients=ci,strings=strings)
            if iteration==2:break
            weights=np.maximum(np.linalg.norm(ci,axis=0),np.linalg.norm(ci,axis=1))
            limit=min(args.half_cap,len(strings)+256)
            chosen=None; chosen_threshold=None
            for threshold in report['settings']['threshold_grid']:
                solver.select_cutoff=threshold
                additions=selected_ci.select_strs(solver,eri4,pairmax,weights,strings,20,15)
                new=np.union1d(strings,additions)
                if len(new)<=limit:
                    chosen=new;chosen_threshold=threshold
            if chosen is None or len(chosen)==len(strings):
                point['stop_reason']='NO_GROWTH_WITHIN_DECLARED_SUPPORT_CAP';break
            stage['expansion_threshold']=chosen_threshold;stage['next_half_strings']=len(chosen)
            previous=np.array(ci);previous_strings=strings.copy();strings=chosen
            save()
        point['status']='complete';save()
    report['status']='complete'
    report['decision']='CROSSING_OBSERVED' if any(s['passes_energy_and_residual'] and s['passes_singlet_check'] for p in report['points'] for s in p['stages']) else 'NO_CROSSING_IN_TESTED_BOUNDED_RECOVERY'
    save()

if __name__=='__main__':main()
