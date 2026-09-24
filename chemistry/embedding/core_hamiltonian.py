"""Frozen-environment core integrals and determinant embedding for 2Fe2S."""
from __future__ import annotations
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Sequence
import numpy as np
from chemistry.budget_sqd.determinants import Determinant

def inverse_permutation(site_to_canonical):
    p=list(map(int,site_to_canonical))
    if sorted(p)!=list(range(len(p))): raise ValueError("not a permutation")
    inv=[0]*len(p)
    for s,c in enumerate(p): inv[c]=s
    return inv

def site_matrix_to_canonical(matrix,site_to_canonical):
    p=np.asarray(site_to_canonical,dtype=int); a=np.asarray(matrix)
    if a.shape!=(len(p),len(p)): raise ValueError("matrix shape mismatch")
    out=np.empty_like(a); out[np.ix_(p,p)]=a; return out

def site_tensor4_to_canonical(tensor,site_to_canonical):
    p=np.asarray(site_to_canonical,dtype=int); a=np.asarray(tensor)
    if a.shape!=(len(p),)*4: raise ValueError("tensor shape mismatch")
    out=np.empty_like(a); out[np.ix_(p,p,p,p)]=a; return out

def single_orbital_probabilities(occupation,double_occupancy,tolerance=1e-12):
    n,d=float(occupation),float(double_occupancy)
    if not np.isfinite(n) or not np.isfinite(d): raise ValueError("nonfinite local density")
    p=[1-n+d,(n-2*d)/2,(n-2*d)/2,d]
    if any(x < -tolerance or x > 1+tolerance for x in p): raise ValueError(f"unphysical local probabilities: {p}")
    p=[min(1.,max(0.,x)) for x in p]
    if abs(sum(p)-1)>5*tolerance: raise ValueError("probabilities do not sum to one")
    return tuple(p)

def single_orbital_entropy(occupation,double_occupancy):
    p=np.asarray(single_orbital_probabilities(occupation,double_occupancy)); p=p[p>0]
    return float(-np.dot(p,np.log(p)))

@dataclass(frozen=True)
class FrozenCore:
    core_orbitals: tuple[int,...]
    environment_orbitals: tuple[int,...]
    environment_occupied: tuple[int,...]
    environment_empty: tuple[int,...]
    nalpha_core: int
    nbeta_core: int
    max_environment_deviation: float
    rms_environment_deviation: float
    squared_deviation: float

def choose_closed_shell_environment(canonical_occupations,core_orbitals,total_electrons=30):
    occ=np.asarray(canonical_occupations,dtype=float); core=tuple(sorted(map(int,core_orbitals)))
    if len(set(core))!=len(core) or any(i<0 or i>=len(occ) for i in core): raise ValueError("invalid core")
    env=tuple(i for i in range(len(occ)) if i not in set(core)); candidates=[]
    for nd in range(len(env)+1):
        ne=int(total_electrons)-2*nd
        if ne<0 or ne>2*len(core) or ne%2: continue
        ranked=sorted(env,key=lambda i:(-occ[i],i)); occupied=tuple(sorted(ranked[:nd]))
        empty=tuple(i for i in env if i not in set(occupied))
        delta=occ[list(env)]-np.asarray([2. if i in occupied else 0. for i in env])
        candidates.append((float(delta@delta),nd,occupied,empty,delta))
    if not candidates: raise ValueError("no feasible balanced frozen environment")
    score,_,occupied,empty,delta=min(candidates,key=lambda x:(x[0],x[1],x[2]))
    ne=int(total_electrons)-2*len(occupied)
    return FrozenCore(core,env,occupied,empty,ne//2,ne//2,float(np.max(np.abs(delta),initial=0.)),
        float(np.sqrt(np.mean(delta**2))) if len(delta) else 0.,score)

def frozen_environment_integrals(h1e,eri,ecore,core_orbitals,environment_occupied):
    """Integrate doubly occupied environment orbitals from chemist ERIs (pq|rs)."""
    h=np.asarray(h1e,dtype=float); g=np.asarray(eri,dtype=float); n=h.shape[0]
    core=tuple(map(int,core_orbitals)); env=tuple(map(int,environment_occupied))
    if h.shape!=(n,n) or g.shape!=(n,n,n,n): raise ValueError("integral shape mismatch")
    if len(set(core))!=len(core) or len(set(env))!=len(env) or set(core)&set(env): raise ValueError("invalid/overlapping orbitals")
    if any(i<0 or i>=n for i in core+env): raise ValueError("orbital index out of range")
    heff=h[np.ix_(core,core)].copy(); const=float(ecore)
    for i in env: const+=2*float(h[i,i])
    for i in env:
        for j in env: const+=2*float(g[i,i,j,j])-float(g[i,j,j,i])
    for ip,p in enumerate(core):
        for iq,q in enumerate(core):
            for i in env: heff[ip,iq]+=2*float(g[p,q,i,i])-float(g[p,i,i,q])
    return heff,g[np.ix_(core,core,core,core)].copy(),const

def embed_core_determinant(det,core_orbitals,environment_occupied,norb_full):
    core=tuple(map(int,core_orbitals))
    if det.alpha.bit_length()>len(core) or det.beta.bit_length()>len(core): raise ValueError("core determinant exceeds space")
    a=sum(1<<core[k] for k in range(len(core)) if det.alpha&(1<<k))
    b=sum(1<<core[k] for k in range(len(core)) if det.beta&(1<<k))
    for i in environment_occupied: a|=1<<int(i); b|=1<<int(i)
    out=Determinant(a,b); out.validate(norb_full,(a.bit_count(),b.bit_count())); return out

def environment_transfer_candidates(det,core_orbitals,environment_occupied,norb_full,max_transfers):
    """Spin-conserving transfers of 1..max_transfers env electrons into core holes."""
    if max_transfers<1: return set()
    core=set(map(int,core_orbitals)); env=set(map(int,environment_occupied)); moves=[]
    for spin,bits in ((0,det.alpha),(1,det.beta)):
        for hole in sorted(env):
            if bits&(1<<hole):
                for particle in sorted(core):
                    if not bits&(1<<particle): moves.append((spin,hole,particle))
    out=set()
    for rank in range(1,min(max_transfers,len(moves))+1):
        for combo in combinations(moves,rank):
            if len({(s,h) for s,h,p in combo})!=rank or len({(s,p) for s,h,p in combo})!=rank: continue
            a,b=det.alpha,det.beta; valid=True
            for spin,hole,particle in combo:
                bits=a if spin==0 else b
                if not bits&(1<<hole) or bits&(1<<particle): valid=False; break
                bits=(bits&~(1<<hole))|(1<<particle)
                if spin==0: a=bits
                else: b=bits
            if valid:
                cand=Determinant(a,b); cand.validate(norb_full,(det.alpha.bit_count(),det.beta.bit_count())); out.add(cand)
    return out

def variational_sanity(energy,reference,tolerance=1e-8):
    if not np.isfinite(energy) or not np.isfinite(reference): raise ValueError("nonfinite energy")
    return float(energy)>=float(reference)-float(tolerance)

def classify_oracle_gate(rows,hamiltonian_ok,replay_ok,hi_vqe_energy=-116.6046821,max_core_configs=1000,max_selected=1000000):
    passing=[]
    for r in rows:
        if (hamiltonian_ok and replay_ok and r.get("status")=="COMPLETE"
            and int(r.get("n_core",max_core_configs+1))<=max_core_configs
            and int(r.get("K_total",max_selected+1))<=max_selected
            and float(r.get("energy_eh",float("inf")))<=hi_vqe_energy
            and all(r.get(k) is True for k in ("replay_passed","hamiltonian_hash_ok","sector_ok","variational_ok"))): passing.append(r)
    if passing: return {"gate":"GO","best":min(passing,key=lambda r:(int(r["n_core"]),int(r["K_total"]),float(r["energy_eh"])))}
    return {"gate":"NO_GO","best":None}

def number_covariance_proxy(p1dm,p2dm):
    """|<n_i n_j>-<n_i><n_j>| using spin-summed Block2 PDM convention."""
    n=np.diag(np.asarray(p1dm,dtype=float)); p2=np.asarray(p2dm,dtype=float)
    if p2.shape!=(len(n),)*4: raise ValueError("PDM2 shape mismatch")
    out=np.zeros((len(n),len(n)),dtype=float)
    for i in range(len(n)):
        for j in range(len(n)):
            if i!=j: out[i,j]=abs(float(p2[i,j,j,i])-n[i]*n[j])
    return out

def embedding_phase(det:Determinant,core_orbitals:Sequence[int],environment_occupied:Sequence[int])->int:
    """Fock-basis phase for ordered-core tensor-product basis embedded in canonical order."""
    core=tuple(map(int,core_orbitals)); env=tuple(map(int,environment_occupied)); parity=0
    for bits in (det.alpha,det.beta):
        for k,p in enumerate(core):
            if bits&(1<<k): parity+=sum(1 for i in env if i<p)
    return -1 if parity%2 else 1

def en_importance(coupling:float,diagonal:float,energy:float,intruder_tolerance:float=1e-8)->float:
    """Positive-denominator Epstein-Nesbet weight; intruders receive infinite priority."""
    v=float(coupling); gap=float(diagonal)-float(energy)
    if not np.isfinite(v) or not np.isfinite(gap): raise ValueError("nonfinite EN input")
    if gap<=intruder_tolerance: return float("inf")
    return v*v/gap

def rank_en_candidates(candidate_data,energy:float,cap:int,intruder_tolerance:float=1e-8):
    """Deterministic top-cap EN ranking from (determinant,V,Haa) triples."""
    rows=[]
    for det,v,haa in candidate_data:
        rows.append((en_importance(v,haa,energy,intruder_tolerance),det))
    rows.sort(key=lambda x:(-x[0],x[1].alpha,x[1].beta))
    return rows[:max(0,int(cap))]
