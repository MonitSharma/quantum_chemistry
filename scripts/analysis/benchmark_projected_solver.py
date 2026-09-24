#!/usr/bin/env python3
"""Reproducible exact-backend and K=1000 projected-solver resource benchmark.

This is an engineering/resource probe only. It never evaluates the RC-HSQD
science panel and does not load any full-CAS vector.
"""
from __future__ import annotations
import hashlib, json, resource, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import hash_determinant_set, Determinant
from chemistry.budget_sqd.matched_proposal_baselines import generate_asci_proposals
from chemistry.budget_sqd.projected_solver_backends import BACKENDS, FrozenCoreProjectedHamiltonian, solve_projected, connected_excitation_counts
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

OUT=ROOT/'results/residual_hsqd/k1000_solver_remediation'
EXPECTED_CORE='b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81'
HAMILTONIAN=ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz'
TOL=1e-9

def rss_peak():
    value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform=='darwin' else value*1024)

def dump(name,obj):
    path=OUT/name; path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')

def build_frozen_core(system):
    proposal=generate_asci_proposals(norb=system.norb,nelec=system.nelec,h1e=system.h1e,eri=system.eri,
        ecore=system.ecore,k_max=1000,core_size=1000,search_size=500,n_iterations=1,seed=0)
    core=tuple(item.determinant for item in proposal.items[:1000])
    actual=hash_determinant_set(core)
    if len(core)!=1000 or actual!=EXPECTED_CORE:
        raise RuntimeError(f'frozen core mismatch: expected {EXPECTED_CORE}, got {actual}')
    return core, {'core_hash':actual,'core_size':len(core),'asci_wall_seconds':proposal.wall_time_seconds,
        'asci_cpu_seconds':proposal.cpu_time_seconds,'asci_peak_bytes':proposal.peak_memory_bytes,
        'asci_method':'generate_asci_proposals; seed=0; search_size=500; iterations=1',
        'oracle_access':False,'full_cas_vector_access':False}

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    system=CanonicalSystem.load(HAMILTONIAN)
    if system.sha256!='60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba':
        raise RuntimeError('pinned Hamiltonian hash mismatch')
    core,core_info=build_frozen_core(system)
    common=dict(norb=system.norb,h1e=system.h1e,eri=system.eri,ecore=system.ecore,nelec=system.nelec)
    rows=[]; reference=None; dense=None
    # Legacy matrix-free is exercised only on a bounded first-100 determinant
    # reference; the other exact backends are benchmarked on all 1000.
    for backend,dets in [('matrix_free_legacy',core[:100]),*[(b,core) for b in BACKENDS if b!='matrix_free_legacy']]:
        start=time.perf_counter(); cpu=time.process_time()
        result=solve_projected(dets,backend=backend,tolerance=TOL,**common)
        row={'backend':backend,'basis_size':len(dets),'energy_Eh':result.energy,'residual_norm_Eh':result.residual_norm,
            'converged':result.converged,'matrix_build_wall_seconds':result.matrix_build_seconds,
            'matrix_build_cpu_seconds':result.matrix_build_cpu_seconds,
            'eigensolver_wall_seconds':result.eigensolver_seconds,'total_wall_seconds':time.perf_counter()-start,
            'eigensolver_cpu_seconds':result.eigensolver_cpu_seconds,
            'total_cpu_seconds':time.process_time()-cpu,'matrix_nnz':result.matrix_nnz,'matrix_bytes':result.matrix_bytes,
            'matvec_count':result.matvec_count,'ncv':result.ncv,'peak_process_rss_bytes':rss_peak(),
            'warm_start_used':result.warm_start_used}
        if backend=='dense_numba':
            dense=build_hamiltonian_matrix(core,**common); reference=result
            row['matrix_max_asymmetry']=float(np.max(np.abs(dense-dense.T)))
        elif len(dets)==1000 and reference:
            row['energy_error_vs_dense_Eh']=abs(result.energy-reference.energy)
            row['eigenvector_overlap_abs']=float(abs(np.vdot(result.coefficients,reference.coefficients)))
        rows.append(row)
        dump('k1000_core_benchmark.json',{'schema_version':1,'status':'BENCHMARKING','frozen_core':core_info,
             'hamiltonian_sha256':system.sha256,'tolerance':TOL,'backend_results':rows,
             'connected_target_counts_per_determinant':connected_excitation_counts(system.norb,system.nelec),
             'note':'No RC-HSQD science panel or full-CAS oracle input was used.'})
    # Reuse H_CC once; build a deterministic, prospective nested addition
    # stream independently of any full-space coefficients.
    rng=np.random.default_rng(20260924)
    pool=[]; core_set=set(core)
    while len(pool)<1000:
        a=np.sort(rng.choice(20,15,replace=False)); b=np.sort(rng.choice(20,15,replace=False))
        d=Determinant(sum(1<<int(x) for x in a),sum(1<<int(x) for x in b))
        if d not in core_set and d not in pool: pool.append(d)
    cache_start=time.perf_counter(); cache_cpu=time.process_time()
    cache=FrozenCoreProjectedHamiltonian.build(core,system.norb,system.h1e,system.eri,system.ecore,system.nelec,
        hamiltonian_hash=system.sha256,tolerance=TOL,backend='csr_numba')
    cache_total_wall=time.perf_counter()-cache_start; cache_total_cpu=time.process_time()-cache_cpu
    hcc_wall=cache.backend_metadata['H_CC_build_seconds']; hcc_cpu=cache.backend_metadata['H_CC_build_cpu_seconds']
    probe={}; nested={}
    for b in (100,250,500,1000):
        nested[b]=pool[:b]
    assembly_start=time.perf_counter(); assembly_cpu=time.process_time(); maximum=cache.build_maximum_augmented(pool); assembly_wall=time.perf_counter()-assembly_start; assembly_cpu=time.process_time()-assembly_cpu
    solve_start=time.perf_counter(); nested_results=cache.solve_nested(nested,tolerance=TOL); nested_wall=time.perf_counter()-solve_start
    for b,result in nested_results.items():
        probe[str(1000+b)]={'K_total':1000+b,'B':b,'H_CC_build_wall_seconds':hcc_wall,'H_CC_build_cpu_seconds':hcc_cpu,
            'core_cache_setup_total_wall_seconds':cache_total_wall,'core_cache_setup_total_cpu_seconds':cache_total_cpu,
            'core_eigensolver_wall_seconds':cache.backend_metadata['core_eigensolver_seconds'],
            'core_eigensolver_cpu_seconds':cache.backend_metadata['core_eigensolver_cpu_seconds'],
            'maximum_augmentation_build_wall_seconds':assembly_wall,'maximum_augmentation_build_cpu_seconds':assembly_cpu,
            **cache.assembly_metadata,'total_nested_solve_wall_seconds':nested_wall,
            'solver_total_wall_seconds':result.wall_seconds,'projected_to_csr_build_seconds':result.matrix_build_seconds,
            'projected_to_csr_build_cpu_seconds':result.matrix_build_cpu_seconds,
            'eigensolver_wall_seconds':result.eigensolver_seconds,'eigensolver_cpu_seconds':result.eigensolver_cpu_seconds,
            'residual_norm_Eh':result.residual_norm,
            'energy_Eh':result.energy,'converged':result.converged,'matrix_bytes':result.matrix_bytes,
            'matrix_nnz':result.matrix_nnz,'matvec_count':result.matvec_count,'ncv':result.ncv,
            'warm_start_used':result.warm_start_used,'peak_process_rss_bytes':rss_peak(),
            'prospective_non_oracle_support':True}
    dump('k1000_core_benchmark.json',{'schema_version':1,'status':'K1000_CORE_BENCHMARK_COMPLETE','frozen_core':core_info,
         'hamiltonian_sha256':system.sha256,'tolerance':TOL,'backend_results':rows,
         'connected_target_counts_per_determinant':connected_excitation_counts(system.norb,system.nelec),
         'note':'No RC-HSQD science panel or full-CAS oracle input was used.'})
    dump('augmentation_probes.json',{'schema_version':1,'backend':'csr_numba','support_seed':20260924,
        'core_hash':EXPECTED_CORE,'maximum_augmentation_build_wall_seconds':assembly_wall,'probes':probe,
        'oracle_access':False,'full_cas_vector_access':False})
    print(json.dumps({'core':core_info,'backend_results':rows,'augmentation_probes':probe},indent=2))

if __name__=='__main__': run()
