from __future__ import annotations
import hashlib
import json
import numpy as np
from chemistry.budget_sqd.determinants import Determinant
from ipie.trial_wavefunction.particle_hole import ParticleHole

def occupations(det: Determinant,norb:int):
    a,b=det.to_occ_list(norb)
    return np.asarray(a,dtype=np.int32),np.asarray(b,dtype=np.int32)

def support_hash(dets):
    payload="".join(f"{d.alpha}:{d.beta}\n" for d in dets).encode()
    return hashlib.sha256(payload).hexdigest()

def make_wfn(dets,coeffs,norb,nelec):
    c=np.asarray(coeffs,dtype=np.complex128)
    if c.shape!=(len(dets),) or not np.all(np.isfinite(c)): raise ValueError("bad coefficient vector")
    norm=np.linalg.norm(c)
    if abs(norm-1)>1e-10: raise ValueError(f"CI coefficient norm {norm}")
    oa=[]; ob=[]
    for d in dets:
        d.validate(norb,nelec); a,b=occupations(d,norb); oa.append(a); ob.append(b)
    return (c,np.asarray(oa,dtype=np.int32),np.asarray(ob,dtype=np.int32))

def make_particle_hole_trial(dets,coeffs,norb,nelec,requested_k):
    wfn=make_wfn(dets,coeffs,norb,nelec)
    if len(dets)!=requested_k: raise ValueError("requested K differs from provided support")
    trial=ParticleHole(wfn,nelec,norb,num_dets_for_props=requested_k,num_dets_for_trial=requested_k,num_det_chunks=1,verbose=False)
    actual=int(trial.num_dets)
    props=int(trial.num_dets_for_props)
    if actual!=requested_k or props!=requested_k or len(trial.coeffs)!=requested_k:
        raise ValueError(f"ipie loaded det mismatch: requested={requested_k}, actual={actual}, props={props}")
    return trial,{"requested_ndets":requested_k,"actual_ndets":actual,"ndets_trial_observables":actual,
                  "ndets_density_mean_field":props,"num_det_chunks":1,"support_sha256":support_hash(dets)}

def ipie_variational_energy(system,ham,dets,coeffs,norb):
    from ipie.estimators.local_energy import variational_energy_ortho_det
    occs=[]
    for d in dets:
        a,b=occupations(d,norb); occs.append(np.asarray(list(map(int,a))+[norb+int(x) for x in b],dtype=np.int32))
    etot,e1,e2=variational_energy_ortho_det(system,ham,occs,np.asarray(coeffs,dtype=np.complex128))
    return float(np.real(etot)),float(np.real(e1)),float(np.real(e2))
