"""Executable sparse ideal simulation of a number-preserving residual circuit.

This is an internal ideal sampler, not a provider emulator or hardware job.  It
uses a classical-mixture state-preparation model: a frozen core determinant is
sampled with probability |c_i|^2, then sparse number-preserving Givens and
Jastrow gates are applied exactly to the resulting computational-basis state.
"""
from __future__ import annotations
import argparse, hashlib, json, math, time
from pathlib import Path
import numpy as np
from pyscf.tools import fcidump
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

def apply_givens(state, spin, p, q, theta):
    bitp, bitq = 1 << p, 1 << q; out={}
    for (a,b), amp in list(state.items()):
        bits=a if spin==0 else b; other=b if spin==0 else a; npair=bits & bitp and not (bits & bitq); qpair=bits & bitq and not (bits & bitp)
        if npair:
            target=bits ^ bitp ^ bitq; key=(target,other) if spin==0 else (other,target); out[key]=out.get(key,0)+amp*math.sin(theta)
        elif qpair:
            target=bits ^ bitp ^ bitq; key=(target,other) if spin==0 else (other,target); out[key]=out.get(key,0)-amp*math.sin(theta)
        else:
            key=(a,b); out[key]=out.get(key,0)+amp*math.cos(theta)
    return out

def apply_jastrow(state, left, right, theta):
    out={}
    for (a,b),amp in state.items():
        def occupied(q): return bool((a if q<20 else b) & (1 << (q if q<20 else q-20)))
        out[(a,b)]=amp*np.exp(-1j*theta) if occupied(left) and occupied(right) else amp
    return out

def normalize(state):
    n=math.sqrt(sum(abs(x)**2 for x in state.values())); return {k:v/n for k,v in state.items()}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--core',type=Path,required=True); ap.add_argument('--fcidump',type=Path,required=True); ap.add_argument('--h1',type=Path,required=True); ap.add_argument('--eri',type=Path,required=True); ap.add_argument('--output',type=Path,required=True); ap.add_argument('--seed',type=int,default=20260826); args=ap.parse_args(); started=time.perf_counter()
    core_payload=json.loads(args.core.read_text()); core=[Determinant(int(x['alpha']),int(x['beta'])) for x in core_payload['determinants']]; coeff=np.asarray(core_payload['coefficients'],float); weights=coeff*coeff; weights/=weights.sum(); rng=np.random.default_rng(args.seed)
    inp=fcidump.read(str(args.fcidump),verbose=0); h1=np.load(args.h1); eri=np.load(args.eri); norb=h1.shape[0]; sector=(core[0].alpha.bit_count(),core[0].beta.bit_count()); ecore=float(inp.get('ECORE',0.0))
    # A deliberately shallow, explicit number-preserving LUCJ/Jastrow instance.
    edges=((0,1),(2,3),(4,5),(6,7),(8,9),(10,11),(12,13),(14,15),(16,17),(18,19)); jedges=((0,20),(1,21),(2,22),(3,23)); angles=tuple(0.11 for _ in edges); jangles=tuple(0.07 for _ in jedges)
    def draw_one(det):
        state={(det.alpha,det.beta):1.0+0j}
        for p,q in edges: state=apply_givens(state,0,p,q,angles[edges.index((p,q))]); state=apply_givens(state,1,p,q,angles[edges.index((p,q))])
        for e,t in zip(jedges,jangles): state=apply_jastrow(state,e[0],e[1],t)
        return normalize(state)
    def sample(shots):
        counts={}
        for _ in range(shots):
            det=core[int(rng.choice(len(core),p=weights))]; state=draw_one(det); keys=list(state); probs=np.asarray([abs(state[k])**2 for k in keys]); probs/=probs.sum(); key=keys[int(rng.choice(len(keys),p=probs))]; counts[key]=counts.get(key,0)+1
        return counts
    budgets=(100,250,500,1000); rows=[]; core_energy=float(np.linalg.eigvalsh(build_hamiltonian_matrix(core,norb,h1,eri,ecore,nelec=sector))[0])
    for b in budgets:
        counts=sample(b); novel=[Determinant(a,beta) for (a,beta) in counts if Determinant(a,beta) not in set(core)]; unique=list(dict.fromkeys(novel)); H=build_hamiltonian_matrix(core+unique,norb,h1,eri,ecore,nelec=sector); energy=float(np.linalg.eigvalsh(H)[0]); rows.append({'shots':b,'unique_novel_determinants':len(unique),'raw_novel_shots':sum(counts.values())-sum(v for k,v in counts.items() if Determinant(*k) in set(core)),'energy_eh':energy,'delta_energy_vs_core_eh':energy-core_energy,'mha_gain_vs_core':(core_energy-energy)*1000,'counts':{f'{a}:{beta}':n for (a,beta),n in counts.items()}})
    payload={'status':'PASS','provider_calls':0,'emulator_hqc':0,'physical_hqc':0,'simulator':'internal_sparse_ideal_shot_sampler_not_provider_emulator','ansatz':'classical_mixture_plus_number_preserving_givens_jastrow','n_qubits':40,'sector':list(sector),'core_sha256':core_payload['core_sha256'],'logical_two_qubit_interactions':len(edges)*2+len(jedges),'state_preparation':'classical mixture sampled from |c_i|^2; coherent sum rejected as unnecessary for this offline tranche','budgets':rows,'wall_seconds':time.perf_counter()-started,'seed':args.seed}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n'); print(json.dumps(payload,indent=2,sort_keys=True)); return 0
if __name__=='__main__': raise SystemExit(main())
