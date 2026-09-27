#!/usr/bin/env python3
"""Tiny Stage 2 preflight against the recovered, frozen K_C=1000 state."""
from __future__ import annotations
import hashlib, json, os, resource, sys, time
from pathlib import Path
import numpy as np
ROOT = Path('/home/hclau/quantum_chemistry')
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.dynamics_proposer import (
    build_projected_hamiltonian, coherent_packet_dynamics,
    determinant_ensemble_dynamics, phase_scrambled_dynamics,
    propose_residual_two_hop, static_joint_distribution,
)

input_dir = ROOT / 'results/dynamical_sci/k1000_v1/input'
output_dir = ROOT / 'results/dynamical_sci/k1000_v1/preflight'
if output_dir.exists():
    raise RuntimeError(f'refusing to overwrite existing preflight directory: {output_dir}')
recovery = json.loads((input_dir/'recovery_manifest.json').read_text())
manifest = json.loads((input_dir/'core_manifest.json').read_text())
system = CanonicalSystem.load(ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
assert system.sha256 == recovery['hamiltonian_sha256'] == manifest['hamiltonian_sha256']
core = tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in manifest['determinants'])
coeff = np.asarray(np.load(input_dir/'core_coefficients.npy',allow_pickle=False),dtype=float)
assert len(core)==1000 and coeff.shape==(1000,)
assert hash_determinant_set(core)==recovery['core_hash']
assert ordered_determinant_hash(core)==recovery['ordered_core_hash']
assert abs(float(np.linalg.norm(coeff))-1.0)<1e-12
for det in core: det.validate(system.norb,system.nelec)
core_hash = recovery['core_hash']
energy = float(recovery['reconstructed_energy_Eh'])

started=time.perf_counter(); rss0=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
A=propose_residual_two_hop(core,coeff,energy,system.norb,system.nelec,
    system.h1e,system.eri,system.ecore,budget=10,beam_size=10)
a_seconds=time.perf_counter()-started
assert len(A.determinants)==10 and not(set(A.determinants)&set(core))
# Freeze a tiny common support for this plumbing preflight only.  The ten
# external items come from Arm A; this is not the confirmatory comparison pool.
basis=core+A.determinants
basis,H=build_projected_hamiltonian(basis,system.norb,system.nelec,
                                     system.h1e,system.eri,system.ecore)
times=(0.1,)
B=determinant_ensemble_dynamics(core,coeff,basis,H,times,chunk_size=100)
C=coherent_packet_dynamics(core,coeff,basis,H,times,packet_size=8)
D=static_joint_distribution(core,coeff)
E=phase_scrambled_dynamics(core,coeff,basis,H,0.1,slices=2,trajectories=8,seed=20260927)

arms={'A_residual_two_hop':A,'B_determinant_ensemble':B,
      'C_coherent_packets':C,'D_static_joint':D,'E_phase_scrambled':E}
summary={}
for name,result in arms.items():
    if name.startswith('A_'):
        summary[name]={'core_hash':core_hash,'core_size':len(core),
            'candidate_count':len(result.determinants),'beam_size':result.beam_size,
            'direct_residual_norm':result.direct_residual_norm,
            'ranking_rule':result.ranking_rule,
            'top10':[{'alpha':d.alpha,'beta':d.beta,'score':(float(s) if np.isfinite(s) else 'Infinity')}
                     for d,s in zip(result.determinants,result.scores)]}
    else:
        novelty=result.ranked(exclude=core)
        summary[name]={'core_hash':core_hash,'core_size':len(core),
            'distribution_basis_size':len(result.determinants),
            'probability_sum':float(result.probabilities.sum()),
            'core_probability_mass':float(sum(p for d,p in zip(result.determinants,result.probabilities) if d in set(core))),
            'external_probability_mass':float(sum(p for d,p in zip(result.determinants,result.probabilities) if d not in set(core))),
            'top10_novel':[{'alpha':d.alpha,'beta':d.beta,'probability':p} for d,p in novelty[:10]],
            'metadata':result.metadata}
assert {x['core_hash'] for x in summary.values()}=={core_hash}
assert {x['core_size'] for x in summary.values()}=={1000}
assert all(np.isclose(x['probability_sum'],1.0,atol=1e-10) for x in summary.values() if 'probability_sum' in x)
result={
 'schema_version':1,'status':'K1000_TINY_PREFLIGHT_PASSED',
 'system':'2fe2s_30e_20o','Hamiltonian_SHA256':system.sha256,
 'source_branch':recovery['source_branch'],'source_commit':recovery['source_commit'],
 'core_hash':core_hash,'ordered_core_hash':recovery['ordered_core_hash'],
 'coefficient_file_sha256':recovery['coefficient_file_sha256'],
 'energy_Eh':energy,'selected_space_residual_norm_Eh':recovery['reconstructed_selected_residual_norm_Eh'],
 'core_size':len(core),'nelec':list(system.nelec),'propagation_basis_size':len(basis),
 'propagation_matrix_nnz':int(H.nnz),'propagation_time_au':[0.1],
 'preflight_candidate_budget':10,'preflight_beam_size':10,
 'shared_support_policy':'core plus Arm A top ten; plumbing preflight only, not a confirmatory support freeze',
 'phase_B_or_full_CAS_oracle_access':False,
 'arm_start_core_hashes':{name:row['core_hash'] for name,row in summary.items()},
 'arms':summary,'arm_A_wall_seconds':a_seconds,
 'preflight_wall_seconds':time.perf_counter()-started,
 'peak_rss_bytes_linux':int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),
 'peak_rss_before_bytes_linux':int(rss0*1024),
 'environment':{key:os.environ.get(key) for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')},
 'command':'nohup env MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/hclau/quantum_chemistry/.venv/bin/python -u scripts/dynamical_sci/run_k1000_preflight.py',
 'note':'Tiny deterministic plumbing preflight only. No confirmatory B={100,250,500,1000} panel run.'}
output_dir.mkdir(parents=True)
(output_dir/'preflight.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps({'status':result['status'],'arm_A_wall_seconds':a_seconds,
 'preflight_wall_seconds':result['preflight_wall_seconds'],'basis_size':len(basis),
 'matrix_nnz':int(H.nnz),'output':str(output_dir/'preflight.json')},indent=2))
