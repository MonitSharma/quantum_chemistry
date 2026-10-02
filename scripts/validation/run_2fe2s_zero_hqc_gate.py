"""Independent-spin sampling ceiling from a copied, certified M=2000 MPS.

No provider imports or execution. Samples are |MPS|^2 draws, not cutoff-CSF
resampling. Source checkpoint files are fingerprinted before/after the run.
"""
from __future__ import annotations
import argparse, hashlib, json, os, resource, shutil, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ORDER = [3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15]
FC_SHA = 'bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
TARGET = -116.6046821

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.hexdigest()

def fingerprint(path):
    files=sorted(p for p in path.iterdir() if 'KET_BEST' in p.name and p.is_file())
    if not files: raise RuntimeError('missing KET_BEST files')
    return {p.name:digest(p) for p in files}

def save(path,data):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    temporary.replace(path)

def sample_mps(out,shots,seeds,threads):
    from pyblock2.driver.core import DMRGDriver,SymmetryTypes
    from block2 import Random,VectorUInt8
    from block2.sz import StochasticPDMRG,UnfusedMPS
    from diagnose_2fe2s_mps_sampler import canonicalize
    parent=ROOT/'results/2fe2s_dmrg_m2000_production'
    source=parent/'replay_best'
    cert=json.loads((parent/'replay_certification.json').read_text())
    cfg=json.loads((parent/'configuration.json').read_text())
    if not cert['passed'] or not cert['checkpoints']['KET_BEST']['passed']:
        raise RuntimeError('MPS replay certificate failed')
    if cfg['fcidump_sha256']!=FC_SHA or cfg['ordering_indices']!=ORDER:
        raise RuntimeError('MPS Hamiltonian/order mismatch')
    before=fingerprint(source); work=out/'mps_copy'
    if work.exists(): raise RuntimeError('choose a fresh output directory')
    shutil.copytree(source,work)
    if fingerprint(work)!=before: raise RuntimeError('copy mismatch')
    driver=DMRGDriver(scratch=str(work),symm_type=SymmetryTypes.SU2,
                      n_threads=threads,stack_mem=4_000_000_000)
    try:
        driver.read_fcidump(str(ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'),pg='c1',iprint=0)
        driver.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=None)
        ket=driver.load_mps('KET_BEST',nroots=1)
        driver.fix_restarting_mps(ket)
        driver.align_mps_center(ket,ref=0)
        zmps=driver.mps_change_to_sz(ket,tag='GATE_SZ',sz=0)
        # Persist the exact converted state; re-open with an SZ driver and do
        # a complete canonicalization sweep before sampling.
        del zmps,ket
    finally: driver.finalize()
    driver=DMRGDriver(scratch=str(work),symm_type=SymmetryTypes.SZ,
                      n_threads=threads,stack_mem=12_000_000_000)
    try:
        driver.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=None)
        zmps=driver.load_mps('GATE_SZ',nroots=1)
        zmps=canonicalize(driver,zmps)
        unfused=UnfusedMPS(zmps)
        sampler=StochasticPDMRG(unfused,unfused,1.0)
        for seed in seeds:
            Random.rand_seed(seed)
            rows=np.zeros((shots*2,2),dtype=np.int64)
            det=VectorUInt8([0]*40)
            t=time.perf_counter()
            for i in range(shots*2):
                sampler.sampling(0,det)
                bits=np.array(det,dtype=np.uint8)
                if bits.shape!=(40,) or np.any(bits>1):
                    raise RuntimeError(f'unexpected sampler encoding: {bits.tolist()}')
                a=sum(int(bits[2*j])<<ORDER[j] for j in range(20))
                b=sum(int(bits[2*j+1])<<ORDER[j] for j in range(20))
                if a.bit_count()!=15 or b.bit_count()!=15:
                    raise RuntimeError('sample electron sector violation')
                rows[i]=(a,b)
                if (i+1)%512==0: print(f'seed={seed} samples={i+1} seconds={time.perf_counter()-t:.1f}',flush=True)
            # Disjoint joint draws ensure genuinely independent spin streams.
            np.savez_compressed(out/f'samples_{seed}.npz',joint=rows,
                alpha=rows[:shots,0],beta=rows[shots:,1],ordering=np.array(ORDER))
        del sampler,unfused,zmps
    finally: driver.finalize()
    if fingerprint(source)!=before: raise RuntimeError('SOURCE CHECKPOINT MODIFIED')
    save(out/'sample_manifest.json',{'source_files':before,'source_unchanged':True,
        'source_energy_eh':cert['checkpoints']['KET_BEST']['replayed_energy_eh'],
        'method':'Block2 SZ StochasticPDMRG |MPS|^2 sampling after exact SU2-to-SZ conversion',
        'spin_streams':'alpha of first N joint draws; beta of separate next N draws',
        'seeds':seeds,'shots_per_spin':shots,'fcidump_sha256':FC_SHA,
        'source_certificate_sha256':digest(parent/'replay_certification.json'),
        'provider_calls':0,'paid_jobs':0})

def evaluate(out,prefixes,seeds,threads,maxdim):
    from pyscf import lib, fci
    from pyscf.fci import selected_ci
    from pyscf.tools import fcidump
    lib.num_threads(threads)
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    data=fcidump.read(str(fc),verbose=False)
    h1,eri,ecore=data['H1'],data['H2'],float(data['ECORE'])
    result={'status':'running','target_eh':TARGET,'margin_target_eh':TARGET-0.0002,
            'fcidump_sha256':FC_SHA,'threads':threads,'max_product_dimension':maxdim,
            'provider_calls':0,'hqc_spent':0,'rows':[]}
    path=out/'gate_result.json'; save(path,result)
    for seed in seeds:
        z=np.load(out/f'samples_{seed}.npz'); alpha,beta=z['alpha'],z['beta']
        for shots in prefixes:
            # Spin-exchange closure: common half-string list, as in singlet SQD.
            strings=np.unique(np.concatenate((alpha[:shots],beta[:shots])))
            dim=int(len(strings)**2)
            row={'seed':seed,'shots_per_spin':shots,'total_spin_circuit_shots':2*shots,
                 'half_strings':len(strings),'product_dimension':dim}
            if dim>maxdim:
                row['status']='RESOURCE_CAP'; result['rows'].append(row);save(path,result);continue
            t=time.perf_counter(); solver=selected_ci.SelectedCI()
            solver.conv_tol=1e-10; solver.max_cycle=120;solver.max_space=24;solver.max_memory=48000
            energy,ci=selected_ci.kernel_fixed_space(solver,h1,eri,20,(15,15),
                (strings,strings),tol=1e-10,max_cycle=120,max_space=24,max_memory=48000,
                ecore=ecore,verbose=4)
            h2=fci.direct_spin1.absorb_h1e(h1,eri,20,(15,15),0.5)
            hc=solver.contract_2e(h2,ci,20,(15,15))
            electronic=float(energy)-ecore
            residual=float(np.linalg.norm(hc-electronic*ci))
            rayleigh=float(np.vdot(ci,hc).real/np.vdot(ci,ci).real+ecore)
            s2=float(solver.spin_square(ci,20,(15,15))[0])
            row.update(status='SOLVED',energy_eh=rayleigh,eigenvalue_eh=float(energy),
                projected_residual_eh=residual,spin_square=s2,
                seconds=time.perf_counter()-t,peak_rss_gib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2,
                beats_target=bool(rayleigh<TARGET and residual<1e-7 and abs(s2)<1e-5),
                beats_margin=bool(rayleigh<TARGET-0.0002 and residual<1e-7 and abs(s2)<1e-5),
                gap_to_target_mha=(rayleigh-TARGET)*1000)
            result['rows'].append(row);save(path,result);print(json.dumps(row),flush=True)
    result['status']='complete'
    result['decision']='PASS_IDEAL_SAMPLING_CEILING' if any(r.get('beats_margin') for r in result['rows']) else 'NO_CROSSING_WITHIN_TESTED_BUDGETS'
    save(path,result)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True)
    ap.add_argument('--threads',type=int,default=8);ap.add_argument('--shots',type=int,default=4096)
    ap.add_argument('--seeds',type=int,nargs='+',default=[20261001,20261002,20261003])
    ap.add_argument('--prefixes',type=int,nargs='+',default=[128,256,512,1024,2048,4096])
    ap.add_argument('--max-dimension',type=int,default=4000000)
    ap.add_argument('--sample-only',action='store_true');ap.add_argument('--evaluate-only',action='store_true')
    ap.add_argument('--validation',type=Path,help='Required passed occupation-validation JSON before evaluating')
    args=ap.parse_args();out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    if digest(fc)!=FC_SHA:raise RuntimeError('Hamiltonian hash mismatch')
    if max(args.prefixes)>args.shots:raise ValueError('prefix exceeds sample count')
    if not args.evaluate_only:sample_mps(out,args.shots,args.seeds,args.threads)
    if not args.sample_only:
        if args.validation is None or not json.loads(args.validation.read_text()).get('passed'):
            raise RuntimeError('energy evaluation requires a passed sample validation')
        evaluate(out,args.prefixes,args.seeds,args.threads,args.max_dimension)

if __name__=='__main__':main()
