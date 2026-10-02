"""Zero-HQC conversion parity, canonicalization and known-distribution tests."""
from __future__ import annotations
import argparse,hashlib,json,shutil,time
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
ORDER=np.array([3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15])

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
    t=p.with_suffix('.tmp');t.write_text(json.dumps(d,indent=2)+'\n');t.replace(p)
def state_check(d,ket,h1,eri,ecore):
    identity=d.get_identity_mpo();mpo=d.get_qc_mpo(h1,eri,ecore=ecore,iprint=0)
    norm=float(d.expectation(ket,identity,ket));energy=float(d.expectation(ket,mpo,ket)/norm)
    p1=np.asarray(d.get_1pdm(ket,iprint=0))
    if p1.ndim==3:p1=p1.sum(axis=0)
    return {'norm':norm,'energy_eh':energy,'occupations_site':np.diag(p1).tolist(),
            'center':int(ket.center),'dot':int(ket.dot),'canonical_form':ket.canonical_form}

def canonicalize(d,ket):
    # Sweep both gauge directions before checking the sampling distribution.
    ket=d.adjust_mps(ket,dot=1)[0]
    d.align_mps_center(ket,ref=ket.n_sites-1)
    d.align_mps_center(ket,ref=0)
    ket.save_data();ket.info.save_data(str(Path(d.scratch)/(ket.info.tag+'-mps_info.bin')))
    return ket

def draw(ket,shots,seed,norb,order):
    from block2 import Random,VectorUInt8
    from block2.sz import StochasticPDMRG,UnfusedMPS
    u=UnfusedMPS(ket);sampler=StochasticPDMRG(u,u,1.0);Random.rand_seed(seed)
    v=VectorUInt8([0]*(2*norb));rows=np.empty((shots,2),dtype=np.int64)
    for i in range(shots):
        sampler.sampling(0,v);bits=np.asarray(v,dtype=np.uint8)
        rows[i,0]=sum(int(bits[2*j])<<int(order[j]) for j in range(norb))
        rows[i,1]=sum(int(bits[2*j+1])<<int(order[j]) for j in range(norb))
        if (i+1)%1024==0:print(f'diagnostic draws {i+1}/{shots}',flush=True)
    return rows

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True)
    ap.add_argument('--mode',choices=['su2','sz','toy'],required=True)
    ap.add_argument('--threads',type=int,default=8);ap.add_argument('--draws',type=int,default=8192)
    args=ap.parse_args();out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    from pyblock2.driver.core import DMRGDriver,SymmetryTypes
    if args.mode=='toy':
        d=DMRGDriver(scratch=str(out/'toy'),symm_type=SymmetryTypes.SZ,n_threads=1,stack_mem=100000000)
        try:
            d.initialize_system(n_sites=4,n_elec=2,spin=0,orb_sym=None)
            ket=d.get_mps_from_csf_coefficients(['ab00','00ab'],[.6,.8],tag='TOY',dot=1,iprint=0)
            ket=canonicalize(d,ket)
            rows=draw(ket,4096,20261002,4,np.arange(4))
            known={(1,2):.36,(4,8):.64}
            observed={pair:float(np.mean(np.all(rows==pair,axis=1))) for pair in known}
            invalid=sum(tuple(map(int,r)) not in known for r in rows)
            passed=invalid==0 and all(abs(observed[k]-v)<6*np.sqrt(v*(1-v)/4096) for k,v in known.items())
            save(out/'toy.json',{'passed':passed,'known':{str(k):v for k,v in known.items()},
                'observed':{str(k):v for k,v in observed.items()},'invalid_draws':invalid})
            print('toy passed',passed,flush=True)
            if not passed:raise RuntimeError('known-distribution sampler fixture failed')
            del ket
        finally:d.finalize()
        return
    parent=ROOT/'results/2fe2s_dmrg_m2000_production';source=parent/'replay_best'
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    if sha(fc)!='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7':raise RuntimeError('Hamiltonian mismatch')
    work=out/'mps_copy'
    if args.mode=='su2':
        if work.exists():raise RuntimeError('fresh output required')
        shutil.copytree(source,work)
        before={p.name:sha(p) for p in source.iterdir() if 'KET_BEST' in p.name and p.is_file()}
    d=DMRGDriver(scratch=str(work),symm_type=SymmetryTypes.SU2 if args.mode=='su2' else SymmetryTypes.SZ,
                 n_threads=args.threads,stack_mem=24000000000 if args.mode=='sz' else 8000000000)
    try:
        d.read_fcidump(str(fc),pg='c1',iprint=0)
        h1=np.asarray(d.h1e)[np.ix_(ORDER,ORDER)]
        eri=d.unpack_g2e(d.g2e,n_sites=20)[np.ix_(ORDER,ORDER,ORDER,ORDER)]
        ecore=float(d.ecore)
        d.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=None)
        if args.mode=='su2':
            ket=d.load_mps('KET_BEST',nroots=1);d.fix_restarting_mps(ket)
            print('checking original SU2',flush=True)
            original=state_check(d,ket,h1,eri,ecore)
            d.align_mps_center(ket,ref=0)
            aligned=state_check(d,ket,h1,eri,ecore)
            zmps=d.mps_change_to_sz(ket,tag='DIAG_SZ',sz=0)
            result={'original':original,'aligned':aligned,'source_files':before,
                'source_unchanged':before=={p.name:sha(p) for p in source.iterdir() if 'KET_BEST' in p.name and p.is_file()}}
            save(out/'su2.json',result);del zmps,ket
        else:
            ket=d.load_mps('DIAG_SZ',nroots=1);d.fix_restarting_mps(ket)
            print('checking converted SZ',flush=True)
            converted=state_check(d,ket,h1,eri,ecore)
            ket=canonicalize(d,ket)
            print('checking recanonicalized SZ',flush=True)
            canonical=state_check(d,ket,h1,eri,ecore)
            # RDM evaluation can move the center; put the sampler back at zero.
            ket=canonicalize(d,ket)
            rows=draw(ket,args.draws,20261002,20,ORDER)
            np.savez_compressed(out/'diagnostic_samples.npz',joint=rows)
            original=json.loads((out/'su2.json').read_text())['original']
            expected=np.empty(20);expected[ORDER]=np.array(original['occupations_site'])
            occ=((rows[:,0,None]>>np.arange(20))&1)+((rows[:,1,None]>>np.arange(20))&1)
            mean=occ.mean(axis=0);se=occ.std(axis=0,ddof=1)/np.sqrt(len(rows))
            parity=abs(canonical['energy_eh']-original['energy_eh'])<1e-8 and np.max(abs(np.array(canonical['occupations_site'])-original['occupations_site']))<1e-7
            sampling=bool(np.all(abs(mean-expected)<6*se+.003))
            result={'converted':converted,'canonicalized':canonical,
                'state_parity_passed':bool(parity),'sampling_passed':sampling,
                'draws':args.draws,'expected_canonical_occupations':expected.tolist(),
                'sampled_canonical_occupations':mean.tolist(),'max_occupation_error':float(abs(mean-expected).max()),
                'provider_calls':0,'hqc_spent':0}
            save(out/'sz.json',result);print(json.dumps(result),flush=True);del ket
            if not parity or not sampling:raise RuntimeError('state/sampler diagnostic failed')
    finally:d.finalize()

if __name__=='__main__':main()
