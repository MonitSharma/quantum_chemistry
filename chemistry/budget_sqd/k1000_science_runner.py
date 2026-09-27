"""Frozen K=1000 RC-HSQD-v1 proposal preparation and exact energy runner.

Preparation creates every proposal and decoded support before the solve phase.
The solve phase requires the committed science-authorization manifest and reads
supports verbatim; it has no proposal-generation code path.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np

from .determinants import Determinant, hash_determinant_set
from .fixed_budget import ordered_determinant_hash
from .half_space_decoder import decode_half_space
from .matched_feature_proposer import propose_matched_feature_classical, propose_sector_random
from .matched_proposal_baselines import generate_asci_proposals
from .projected_solver_backends import FrozenCoreProjectedHamiltonian, solve_projected
from .residual_features import ResidualFeatureArtifact, compress_external_residual_profiled
from .residual_hsqd_sampler import (make_reference_manifest, propose_dephased,
                                    propose_feature_blind, propose_rc_hsqd)
from .external_residual import evaluate_external_residual
from .system import CanonicalSystem

K_CORE=1000
SEARCH_SIZE=500
CORE_SEED=0
SEEDS=(20261001,20261002,20261003,20261004,20261005,20261006,20261007,20261008,20261009,20261010)
PRIMARY=SEEDS[:3]
REPLICATION=SEEDS[3:]
FAMILIES=('sector_random','matched-feature-spin-swap-v1','ordinary-half-space-v1',
          'matched-feature-dephased-givens-v1','RC-HSQD-v1')
BUDGETS=(100,250,500,1000)
SAMPLES=512
PAIR_CAP=20000
TOL=1e-9
CORE_HASH='b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81'
HAMILTONIAN_HASH='60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba'
AUTH_PATH=Path('research/2fe2s/hybrid/RESIDUAL_HSQD_K1000_SCIENCE_AUTHORIZATION.json')

def sha256_bytes(value:bytes)->str:
    return hashlib.sha256(value).hexdigest()

def digest(value:Any)->str:
    return sha256_bytes(json.dumps(value,sort_keys=True,separators=(',',':'),default=str).encode())

def write_json(path:Path,value:Any)->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
    os.replace(temp,path)

def _stream_payload(stream):
    return {'spin':stream.spin,'seed':stream.seed,'proposer':stream.proposer,
            'samples':list(stream.samples),'stream_hash':stream.stream_hash,
            'metadata':list(stream.metadata)}

def _load_stream_payload(path:Path):
    from .half_space_decoder import SpinSampleStream
    obj=json.loads(path.read_text())
    stream=SpinSampleStream(obj['spin'],tuple(map(int,obj['samples'])),obj['seed'],obj['proposer'],tuple(tuple(x) for x in obj['metadata']))
    if stream.stream_hash!=obj['stream_hash']:
        raise ValueError(f'stream hash mismatch: {path}')
    return stream,obj

def _core(system:CanonicalSystem):
    proposal=generate_asci_proposals(norb=system.norb,nelec=system.nelec,h1e=system.h1e,eri=system.eri,
        ecore=system.ecore,k_max=K_CORE,core_size=K_CORE,search_size=SEARCH_SIZE,n_iterations=1,seed=CORE_SEED)
    dets=tuple(x.determinant for x in proposal.items[:K_CORE])
    if len(dets)!=K_CORE or hash_determinant_set(dets)!=CORE_HASH:
        raise RuntimeError('frozen K_C=1000 determinant hash mismatch; stopping before feature/proposal generation')
    return dets,proposal

def validate_nested_supports(supports:dict[int,tuple[Determinant,...]])->None:
    if tuple(sorted(supports))!=BUDGETS: raise ValueError('support budgets differ from frozen B ladder')
    maximum=supports[BUDGETS[-1]]
    for budget in BUDGETS:
        if supports[budget]!=maximum[:len(supports[budget])]:
            raise ValueError(f'B={budget} support is not an exact prefix of B={BUDGETS[-1]}')

def validate_proposal_freeze(freeze:dict)->None:
    expected={(s,f,b) for s in SEEDS for f in FAMILIES for b in BUDGETS}
    rows=freeze.get('frozen_rows',[])
    observed={(r.get('seed'),r.get('proposer'),r.get('requested_B')) for r in rows}
    if len(rows)!=200 or observed!=expected: raise ValueError('proposal freeze must have exactly the 200 frozen seed/family/B rows')
    if freeze.get('augmented_energy_evaluations')!=0: raise ValueError('proposal freeze must precede augmented energies')
    if any(any(k in r for k in ('E_aug_Eh','G_Eh','energy_Eh')) for r in rows):
        raise ValueError('proposal freeze contains energy outcomes')
    claimed=freeze.get('proposal_freeze_hash')
    content=dict(freeze); content.pop('proposal_freeze_hash',None)
    if claimed!=digest(content): raise ValueError('proposal freeze checksum mismatch')

def _propose(family,features,core,refs,seed,norb,nelec):
    if family=='sector_random':
        result=propose_sector_random(norb=norb,nelec=nelec,samples_per_spin=SAMPLES,seed=seed)
        return result.alpha,result.beta,result.proposer_hash,{'proposer_version':'sector-random-v1'}
    if family=='matched-feature-spin-swap-v1':
        result=propose_matched_feature_classical(features,core,samples_per_spin=SAMPLES,seed=seed,reference_manifest=refs)
        return result.alpha,result.beta,result.proposer_hash,{'proposer_version':'matched-feature-spin-swap-v1'}
    if family=='ordinary-half-space-v1':
        a,b=propose_feature_blind(features,refs,seed=seed)
        return a,b,digest({'family':family,'seed':seed,'alpha':a.stream_hash,'beta':b.stream_hash,'reference':refs.manifest_hash}),{'proposer_version':family}
    if family=='matched-feature-dephased-givens-v1':
        a,b=propose_dephased(features,refs,seed=seed)
        return a,b,digest({'family':family,'seed':seed,'alpha':a.stream_hash,'beta':b.stream_hash,'reference':refs.manifest_hash}),{'proposer_version':family}
    if family=='RC-HSQD-v1':
        a,b,meta=propose_rc_hsqd(features,refs,seed=seed)
        meta=dict(meta); specs=meta.pop('specs')
        return a,b,digest({'family':family,'seed':seed,'alpha':a.stream_hash,'beta':b.stream_hash,'reference':refs.manifest_hash}),{**meta,'proposer_version':family,'circuit_specs':specs}
    raise ValueError(f'unknown proposer family: {family}')

def prepare_science(root:Path,output:Path)->dict:
    """Build frozen core/features and all 200 support rows; never evaluates E_aug."""
    root=root.resolve(); output=output.resolve()
    if (output/'rows').exists() and any((output/'rows').rglob('*.json')):
        raise RuntimeError('science rows already exist; preparation must not rewrite frozen experiment inputs')
    if (output/'proposal_freeze.json').exists():
        raise RuntimeError('proposal freeze already exists; never regenerate or replace frozen supports')
    amendment=json.loads((root/'research/2fe2s/hybrid/RESIDUAL_HSQD_K1000_EXECUTION_PREREGISTRATION_v1_1.json').read_text())
    if amendment['primary_seeds']!=list(PRIMARY) or amendment['replication_seeds']!=list(REPLICATION): raise RuntimeError('frozen seed panels mismatch')
    system=CanonicalSystem.load(root/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
    if system.sha256!=HAMILTONIAN_HASH: raise RuntimeError('pinned Hamiltonian hash mismatch')
    core,asci=_core(system)
    cache=FrozenCoreProjectedHamiltonian.build(core,system.norb,system.h1e,system.eri,system.ecore,system.nelec,
        hamiltonian_hash=system.sha256,tolerance=TOL,backend='csr_numba')
    if cache.core_hash!=CORE_HASH or cache.backend_metadata['core_residual_norm']>TOL:
        raise RuntimeError('frozen core solve/hash failed acceptance')
    core_coeff_hash=sha256_bytes(np.asarray(cache.core_coefficients,dtype='<f8').tobytes())
    hcc_hash=sha256_bytes(np.asarray(cache.h_cc,dtype='<f8').tobytes(order='C'))
    core_payload={'schema_version':1,'method':'fixed_iteration_asci','K_C':K_CORE,'core_size':len(core),
        'seed':CORE_SEED,'search_size':SEARCH_SIZE,'iterations':1,'core_hash':cache.core_hash,
        'ordered_core_hash':ordered_determinant_hash(core),'determinants':[{'alpha':d.alpha,'beta':d.beta} for d in core],
        'hamiltonian_sha256':system.sha256,'energy_Eh':cache.core_energy,'residual_norm_Eh':cache.backend_metadata['core_residual_norm'],
        'backend':'csr_numba','backend_version':cache.backend_metadata['version'],'core_coefficients_sha256':core_coeff_hash,
        'H_CC_sha256':hcc_hash,'H_CC_nnz':int(np.count_nonzero(cache.h_cc)),'H_CC_bytes':int(cache.h_cc.nbytes),
        'H_CC_build_wall_seconds':cache.backend_metadata['H_CC_build_seconds'],'H_CC_build_cpu_seconds':cache.backend_metadata['H_CC_build_cpu_seconds'],
        'core_eigensolver_wall_seconds':cache.backend_metadata['core_eigensolver_seconds'],
        'core_eigensolver_cpu_seconds':cache.backend_metadata['core_eigensolver_cpu_seconds'],
        'asci_wall_seconds':asci.wall_time_seconds,'asci_cpu_seconds':asci.cpu_time_seconds,
        'oracle_access':False,'tracker_vector_access':False}
    output.mkdir(parents=True,exist_ok=True)
    write_json(output/'core_manifest.json',core_payload)
    ext_start=time.perf_counter(); ext=evaluate_external_residual(core,cache.core_coefficients,cache.core_energy,
        system.h1e,system.eri,system.ecore,system.nelec,projected_residual_norm=cache.backend_metadata['core_residual_norm'])
    ext_wall=time.perf_counter()-ext_start
    features,feature_timing=compress_external_residual_profiled(ext,core,norb=system.norb,nelec=system.nelec,hamiltonian_hash=system.sha256)
    write_json(output/'residual_features.json',features.to_dict())
    core_payload['feature_hash']=features.feature_hash; write_json(output/'core_manifest.json',core_payload)
    write_json(output/'feature_timing.json',{'external_residual_construction_seconds':ext_wall,
        'external_candidate_count':ext.external_candidate_count,'external_residual_norm_Eh':ext.external_residual_norm,
        **feature_timing,'feature_hash':features.feature_hash,'core_hash':cache.core_hash,'peak_rss_bytes':_rss_bytes(),
        'oracle_access':False,'determinant_level_residuals_exposed_to_proposers':False})
    del ext
    entries=[]; resources=[]
    for seed in SEEDS:
        refs=make_reference_manifest(core,samples=SAMPLES,seed=seed,norb=system.norb)
        write_json(output/'references'/f'{seed}.json',{'seed':seed,'core_hash':cache.core_hash,'policy':refs.policy,
            'alpha':list(refs.alpha),'beta':list(refs.beta),'manifest_hash':refs.manifest_hash})
        seed_resource={'seed':seed,'reference_manifest_hash':refs.manifest_hash,'families':{}}
        for family in FAMILIES:
            t=time.perf_counter(); a,b,proposer_hash,meta=_propose(family,features,core,refs,seed,system.norb,system.nelec)
            proposal_wall=time.perf_counter()-t
            proposal_dir=output/'proposals'/str(seed)/family
            for stream in (a,b): write_json(proposal_dir/f'{stream.spin}.json',_stream_payload(stream))
            circuit_specs=meta.pop('circuit_specs',None)
            if circuit_specs is not None:
                write_json(output/'circuits'/str(seed)/f'{family}.json',{'seed':seed,'proposer':family,
                    'core_hash':cache.core_hash,'feature_hash':features.feature_hash,'reference_manifest_hash':refs.manifest_hash,
                    'specs':circuit_specs,'specs_hash':digest(circuit_specs)})
            decoded={}
            for budget in BUDGETS:
                d=decode_half_space(a,b,core,norb=system.norb,nelec=system.nelec,B=budget,pair_candidate_cap=PAIR_CAP)
                decoded[budget]=d
            maximum=decoded[max(BUDGETS)].additions
            validate_nested_supports({b:decoded[b].additions for b in BUDGETS})
            for budget in BUDGETS:
                d=decoded[budget]
                if d.additions!=maximum[:len(d.additions)]: raise RuntimeError(f'non-nested decoder supports: seed={seed} family={family} B={budget}')
                support={'seed':seed,'proposer':family,'requested_B':budget,'returned_B':d.returned_B,
                    'status':d.status,'additions':[{'alpha':x.alpha,'beta':x.beta} for x in d.additions],
                    'additions_hash':d.additions_hash,'ordered_additions_hash':ordered_determinant_hash(d.additions),
                    'decoder_hash':d.decoder_hash,'pairs_considered':d.pairs_considered,
                    'pair_candidate_cap':d.pair_candidate_cap,'alpha_sample_count':d.alpha_sample_count,
                    'beta_sample_count':d.beta_sample_count,'unique_alpha':d.unique_alpha,'unique_beta':d.unique_beta,
                    'pairing_runtime_seconds':d.pairing_runtime_seconds,'screening_runtime_seconds':d.screening_runtime_seconds}
                write_json(output/'decoded_supports'/str(seed)/family/f'B{budget}.json',support)
                entries.append({'seed':seed,'panel':'primary' if seed in PRIMARY else 'replication','proposer':family,
                    'proposer_version':meta['proposer_version'],'proposer_hash':proposer_hash,
                    'reference_manifest_hash':refs.manifest_hash,'alpha_stream_hash':a.stream_hash,'beta_stream_hash':b.stream_hash,
                    'core_hash':cache.core_hash,'feature_hash':features.feature_hash,'requested_B':budget,
                    'returned_B':d.returned_B,'support_status':d.status,'additions_hash':d.additions_hash,
                    'ordered_additions_hash':ordered_determinant_hash(d.additions),'decoder_hash':d.decoder_hash,
                    'pairs_considered':d.pairs_considered,'pair_candidate_cap':PAIR_CAP})
            seed_resource['families'][family]={'proposal_wall_seconds':proposal_wall,'proposal_metadata':meta,
                'unique_alpha':len(set(a.samples)),'unique_beta':len(set(b.samples)),'alpha_stream_hash':a.stream_hash,
                'beta_stream_hash':b.stream_hash,'proposal_hash':proposer_hash,
                'support_shortfalls':sum(decoded[x].returned_B!=x for x in BUDGETS)}
        resources.append(seed_resource); write_json(output/'proposal_resources'/f'{seed}.json',seed_resource)
    freeze={'schema_version':1,'status':'PROPOSALS_FROZEN_NO_AUGMENTED_ENERGIES','core_hash':cache.core_hash,
        'feature_hash':features.feature_hash,'hamiltonian_sha256':system.sha256,'seed_panels':{'primary':list(PRIMARY),'replication':list(REPLICATION)},
        'proposer_families':list(FAMILIES),'budgets':list(BUDGETS),'samples_per_spin':SAMPLES,'pair_candidate_cap':PAIR_CAP,
        'decoder_version':'frequency-product-heap-v1','frozen_rows':entries,
        'support_shortfall_count':sum(x['returned_B']!=x['requested_B'] for x in entries),
        'proposal_resources':resources,'augmented_energy_evaluations':0,'oracle_access':False,'provider_calls':0,'hardware_calls':0}
    freeze['proposal_freeze_hash']=digest(freeze); write_json(output/'proposal_freeze.json',freeze)
    validate_proposal_freeze(freeze)
    return freeze

def _rss_bytes():
    import resource,sys
    v=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return v if sys.platform=='darwin' else v*1024

def execute_science(root:Path,output:Path,repo_head:str)->dict:
    """Solve frozen supports only; authorization must be committed in current HEAD."""
    root=root.resolve(); output=output.resolve(); auth_path=root/AUTH_PATH
    if not auth_path.exists(): raise RuntimeError('science authorization artifact is required')
    auth=json.loads(auth_path.read_text())
    auth_content=dict(auth); auth_digest=auth_content.pop('authorization_hash',None)
    if auth.get('status')!='AUTHORIZED_OFFLINE_FROZEN_PANEL' or auth_digest!=digest(auth_content):
        raise RuntimeError('science authorization status/checksum is invalid')
    ancestor=subprocess.run(['git','merge-base','--is-ancestor',auth['proposal_freeze_commit'],repo_head],cwd=root,check=False)
    if ancestor.returncode!=0: raise RuntimeError('proposal-freeze commit is not an ancestor of current HEAD')
    freeze=json.loads((output/'proposal_freeze.json').read_text())
    validate_proposal_freeze(freeze)
    if freeze['status']!='PROPOSALS_FROZEN_NO_AUGMENTED_ENERGIES' or len(freeze['frozen_rows'])!=200:
        raise RuntimeError('proposal freeze is incomplete')
    if auth['proposal_freeze_hash']!=freeze['proposal_freeze_hash'] or auth['core_hash']!=CORE_HASH or auth['feature_hash']!=freeze['feature_hash']:
        raise RuntimeError('authorization hashes do not match proposal freeze')
    if auth['solver_backend']!='csr_numba' or auth['solver_tolerance']!=TOL: raise RuntimeError('solver differs from authorization')
    if auth.get('hamiltonian_sha256')!=HAMILTONIAN_HASH or auth.get('proposer_families')!=list(FAMILIES):
        raise RuntimeError('authorization scientific settings differ from the frozen protocol')
    if auth.get('seed_panels')!={'primary':list(PRIMARY),'replication':list(REPLICATION)} or auth.get('budgets')!=list(BUDGETS):
        raise RuntimeError('authorization seed or budget panel mismatch')
    if auth.get('projected_solver_sha256')!=sha256_bytes((root/'chemistry/budget_sqd/projected_solver_backends.py').read_bytes()):
        raise RuntimeError('projected solver implementation changed after authorization')
    system=CanonicalSystem.load(root/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
    if system.sha256!=HAMILTONIAN_HASH: raise RuntimeError('Hamiltonian hash mismatch')
    core_payload=json.loads((output/'core_manifest.json').read_text())
    core=tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in core_payload['determinants'])
    if hash_determinant_set(core)!=CORE_HASH: raise RuntimeError('core manifest hash mismatch')
    cache=FrozenCoreProjectedHamiltonian.build(core,system.norb,system.h1e,system.eri,system.ecore,system.nelec,
        hamiltonian_hash=system.sha256,tolerance=TOL,backend='csr_numba')
    if abs(cache.core_energy-float(core_payload['energy_Eh']))>1e-10 or cache.backend_metadata['core_residual_norm']>TOL:
        raise RuntimeError('reconstructed frozen core energy/residual mismatch')
    feature_payload=json.loads((output/'residual_features.json').read_text())
    if feature_payload.get('feature_hash')!=freeze['feature_hash'] or core_payload.get('feature_hash')!=freeze['feature_hash']:
        raise RuntimeError('persisted aggregate feature artifact does not match the freeze')
    allrows=[]
    for seed in SEEDS:
        ref=json.loads((output/'references'/f'{seed}.json').read_text())
        for family in FAMILIES:
            supports={b:json.loads((output/'decoded_supports'/str(seed)/family/f'B{b}.json').read_text()) for b in BUDGETS}
            additions={b:tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in supports[b]['additions']) for b in BUDGETS}
            validate_nested_supports(additions)
            largest=additions[1000]
            for b in BUDGETS:
                if ordered_determinant_hash(additions[b])!=supports[b]['ordered_additions_hash']:
                    raise RuntimeError(f'frozen support hash mismatch: {seed}/{family}/B{b}')
            maxmat=cache.build_maximum_augmented(largest)
            previous=cache.core_coefficients
            results_for_stream={}
            for b in BUDGETS:
                support=supports[b]; nadd=len(additions[b]); size=len(core)+nadd
                rowpath=output/'rows'/str(seed)/family/f'B{b}.json'
                coeffpath=output/'checkpoints'/str(seed)/family/f'B{b}.npz'
                if rowpath.exists():
                    row=json.loads(rowpath.read_text())
                    if not row.get('converged') or row.get('additions_hash')!=support['additions_hash'] or row.get('authorization_hash')!=auth['authorization_hash']:
                        raise RuntimeError(f'completed row failed resume validation: {rowpath}')
                    results_for_stream[b]=row
                    if coeffpath.exists():
                        with np.load(coeffpath) as z: previous=np.asarray(z['coefficients'],dtype=float)
                    continue
                v0=np.zeros(size); v0[:min(len(previous),size)]=previous[:min(len(previous),size)]
                if not np.linalg.norm(v0): v0[:len(cache.core_coefficients)]=cache.core_coefficients
                started=time.perf_counter(); cpu=time.process_time()
                solved=solve_projected(core+additions[b],system.norb,system.h1e,system.eri,system.ecore,system.nelec,
                    backend='csr_numba',tolerance=TOL,v0=v0,dense_matrix=maxmat[:size,:size])
                wall=time.perf_counter()-started; cpu_s=time.process_time()-cpu
                if not solved.converged or solved.residual_norm>TOL:
                    raise RuntimeError(f'eigensolver residual rejected: {seed}/{family}/B{b} residual={solved.residual_norm}')
                row={'seed':seed,'panel':'primary' if seed in PRIMARY else 'replication','proposer':family,
                    'requested_B':b,'returned_B':support['returned_B'],'support_status':support['status'],
                    'additions_hash':support['additions_hash'],'ordered_additions_hash':support['ordered_additions_hash'],
                    'decoder_hash':support['decoder_hash'],'pairs_considered':support['pairs_considered'],
                    'basis_size':size,'E_core_Eh':cache.core_energy,'E_aug_Eh':solved.energy,'G_Eh':cache.core_energy-solved.energy,
                    'residual_norm_Eh':solved.residual_norm,'converged':solved.converged,'backend':solved.backend,
                    'backend_version':'projected-backend-v1','solver_tolerance':TOL,
                    'H_CA_H_AA_cached_build_seconds':cache.assembly_metadata,
                    'projected_to_csr_build_seconds':solved.matrix_build_seconds,
                    'projected_to_csr_build_cpu_seconds':solved.matrix_build_cpu_seconds,
                    'eigensolver_wall_seconds':solved.eigensolver_seconds,'eigensolver_cpu_seconds':solved.eigensolver_cpu_seconds,
                    'total_solve_wall_seconds':wall,'total_solve_cpu_seconds':cpu_s,'matrix_nnz':solved.matrix_nnz,
                    'matrix_bytes':solved.matrix_bytes,'matvec_count':solved.matvec_count,'ncv':solved.ncv,
                    'warm_start_used':solved.warm_start_used,'peak_rss_bytes':_rss_bytes(),
                    'core_hash':CORE_HASH,'feature_hash':freeze['feature_hash'],'reference_manifest_hash':ref['manifest_hash'],
                    'authorization_hash':auth['authorization_hash']}
                # Store restart vector atomically before publishing the completed row.
                coeffpath.parent.mkdir(parents=True,exist_ok=True); temp=coeffpath.with_suffix('.npz.tmp')
                with temp.open('wb') as handle: np.savez_compressed(handle,coefficients=solved.coefficients)
                os.replace(temp,coeffpath); write_json(rowpath,row)
                previous=solved.coefficients; results_for_stream[b]=row
            allrows.extend(results_for_stream[b] for b in BUDGETS)
    return {'rows':allrows,'row_count':len(allrows),'authorization_hash':auth['authorization_hash']}
