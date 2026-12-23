"""Rayleigh-Ritz in the exact singlet projections of sampled 72q determinants.

For 2n singly occupied orbitals, integrating a global spin rotation gives
P_ij=(-1)^k/[(n+1) binom(n,k)] in site-spin order, where k up spins switch
sites. Convert to alpha-then-beta fermion order before applying Slater-Condon.
The spin-free H commutes with P, so one projection suffices in <i|H P|j>.
"""
import hashlib
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"scripts/track_c")]
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import joint_matrix_element
from n2_core_logical_422_qpe import read_fcidump_numpy

OUT=ROOT/"results/helios1_pathways_n2_followup"


def bits(mask):
    while mask:
        bit=mask & -mask
        yield bit
        mask ^= bit


def site_sign(det):
    inversions=sum((det.beta & (b-1)).bit_count() for b in bits(det.alpha))
    return -1 if inversions%2 else 1


def overlap(left,right):
    single=right.alpha ^ right.beta
    if (left.alpha ^ left.beta)!=single or (left.alpha & left.beta)!=(right.alpha & right.beta):
        return 0.
    n=single.bit_count()//2
    k=(left.alpha ^ right.alpha).bit_count()//2
    return site_sign(left)*site_sign(right)*(-1)**k/((n+1)*math.comb(n,k))


def neighbors(source,target):
    """Generate precisely the target occupations connected by up to two excitations."""
    singles=target.alpha ^ target.beta
    doubles=target.alpha & target.beta
    common=singles & (source.alpha ^ source.beta)
    changed=singles ^ common
    # Start by preserving the spins of shared singly occupied sites.
    for assigned in itertools.product((False,True),repeat=changed.bit_count()):
        a=doubles | (source.alpha & common) | sum(b for b,up in zip(bits(changed),assigned) if up)
        b=doubles | (singles & ~a)
        distance=(source.alpha^a).bit_count()+(source.beta^b).bit_count()
        if distance>4:
            continue
        for flips in range((4-distance)//2+1):
            for subset in itertools.combinations(bits(common),flips):
                flip=sum(subset)
                aa,bb=a^flip,b^flip
                if aa.bit_count()==source.alpha.bit_count():
                    yield Determinant(aa,bb)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--dimer-csf",action="store_true")
    dimer=parser.parse_args().dimer_csf
    shots=next((ROOT/"results/hardware_track_a_helios1").glob("*72q*dedup.npz"))
    assert hashlib.sha256(shots.read_bytes()).hexdigest()=="2f4f5e8fe2997855745d018e149b01cf310b5e5f56d8bfa9312093d0a344a097"
    norb,nelec,e0,h,g,sha=read_fcidump_numpy(OUT/"fe4s4_p2b.fcidump")
    params=np.load(ROOT/"results/fe4s4_swarm/p2b_circuit_params.npz")
    assert sha=="ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f"
    assert (norb,nelec)==(36,54) and abs(e0)<1e-10 and np.max(abs(h-params["h1"]))<1e-10
    archive=np.load(shots)
    dets=[Determinant(int(a),int(b)) for a,b in zip(archive["alphas"],archive["betas"])
          if int(a).bit_count()==int(b).bit_count()==27]
    prefix="cubane_dimer" if dimer else "cubane"
    if dimer:
        order=json.loads((ROOT/"results/fe4s4_swarm/flagship_12_34_m3000/progress.json").read_text())["order"]
        h=h[np.ix_(order,order)]
        g=g[np.ix_(order,order,order,order)]
        patterns=[]
        csfs=[]
        for det in dets:
            occ=[((det.alpha>>p)&1)+((det.beta>>p)&1) for p in order]
            left=occ.count(1)//2
            a=b=0
            row=[]
            for p,n in enumerate(occ):
                if n==1:
                    if left:
                        a|=1<<p
                        left-=1
                        row.append("+")
                    else:
                        b|=1<<p
                        row.append("-")
                else:
                    if n==2:
                        a|=1<<p
                        b|=1<<p
                    row.append(str(n))
            patterns.append(Determinant(a,b))
            csfs.append("".join(row))
        dets=patterns
    occupations=[(d.alpha^d.beta,d.alpha&d.beta) for d in dets]
    assert len(set(occupations))==len(dets)==370
    norm=np.array([math.sqrt(overlap(d,d)) for d in dets])
    def element(i,j):
        return sum(joint_matrix_element(dets[i],mid,norb,h,g,e0)*overlap(mid,dets[j])
                   for mid in neighbors(dets[i],dets[j]))/(norm[i]*norm[j])
    raw=np.zeros((len(dets),len(dets)))
    projected=np.zeros_like(raw)
    checked=0
    for i,left in enumerate(dets):
        s1,d1=occupations[i]
        for j in range(i+1):
            s2,d2=occupations[j]
            # Sum |n_p(left)-n_p(right)| via occupied/occupied-twice masks.
            distance=((s1|d1)^(s2|d2)).bit_count()+(d1^d2).bit_count()
            if distance>4:
                continue
            raw[i,j]=raw[j,i]=joint_matrix_element(left,dets[j],norb,h,g,e0)
            val=element(i,j)
            if j<i and abs(val)>1e-9 and checked<45:
                assert abs(val-element(j,i))<2e-10
                checked+=1
            projected[i,j]=projected[j,i]=val
    # Independent explicit singlet expansion on the smallest sampled spin pattern.
    idx=min(range(len(dets)),key=lambda i:occupations[i][0].bit_count())
    single,double=occupations[idx]
    ref=dets[idx]
    amplitudes={}
    raised={}
    for ups in itertools.combinations(bits(single),single.bit_count()//2):
        a=sum(ups)
        det=Determinant(double|a,double|(single^a))
        amp=overlap(det,ref)/norm[idx]
        amplitudes[det]=amp
        for bit in bits(det.beta & ~det.alpha):
            k=(det.beta&(bit-1)).bit_count()+det.alpha.bit_count()+(det.alpha&(bit-1)).bit_count()
            key=(det.alpha|bit,det.beta^bit)
            raised[key]=raised.get(key,0)+(-1)**k*amp
    assert abs(sum(v*v for v in amplitudes.values())-1)<1e-11 and sum(v*v for v in raised.values())<1e-15
    # At diagonal, the spin-free H reduces to diagonal integrals plus same-site-list spin exchange.
    # Explicitly contract the expansion independently using fixed spatial occupations.
    jmat=np.einsum("iijj->ij",g)
    kmat=np.einsum("ijji->ij",g)
    occ=np.array([int(bool(ref.alpha & (1<<p)))+int(bool(ref.beta & (1<<p))) for p in range(norb)])
    constant=e0+occ@np.diag(h)+.5*occ@jmat@occ
    check_energy=0.
    for d,c in amplitudes.items():
        oa=np.array([(d.alpha>>p)&1 for p in range(norb)])
        ob=occ-oa
        diag=constant-.5*(oa@kmat@oa+ob@kmat@ob)
        off=0.
        for p in bits(d.alpha & single):
            for q in bits(d.beta & single):
                other=Determinant(d.alpha^p^q,d.beta^p^q)
                off-=site_sign(d)*site_sign(other)*kmat[p.bit_length()-1,q.bit_length()-1]*amplitudes[other]
        check_energy+=c*(diag*c+off)
    assert abs(check_energy-projected[idx,idx])<1e-8
    E,C=eigh(projected,subset_by_index=[0,0])
    residual=np.linalg.norm(projected@C[:,0]-E[0]*C[:,0])
    assert checked>0 and residual<1e-9
    raw_e=float(eigh(raw,eigvals_only=True,subset_by_index=[0,0])[0])
    np.savez_compressed(OUT/(prefix+"_singlet_ritz.npz"),alphas=[d.alpha for d in dets],
          betas=[d.beta for d in dets],coefficients=C[:,0],projected_h=projected)
    result=dict(prior_helios1_job="5f665668-d0e7-480c-a24c-b08e01b357c8",additional_hqc=0,
        n_sampled=500,n_accepted=394,dimension=len(dets),raw_joint_ritz_eh=raw_e,
        singlet_ritz_eh=float(E[0]),projected_residual_eh=residual,hamiltonian_sha256=sha,
        single_csf_validation_delta_eh=float(check_energy-projected[idx,idx]),
        gap_to_m3000_meh=1000*(E[0]+327.24004449))
    if dimer:
        trial=dict(csfs=csfs,order=order,coef_site=[float(c)*site_sign(d) for c,d in zip(C[:,0],dets)],
                   target_energy=float(E[0]),rotated_sha256=sha)
        (OUT/"cubane_trial.json").write_text(json.dumps(trial,indent=2))
    (OUT/(prefix+"_electronic_energy.json")).write_text(json.dumps(result,indent=2))
    print(result)

if __name__=="__main__":
    main()
