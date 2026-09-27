#!/usr/bin/env python3
"""Run the exploratory five-arm K_C=1000 mathematical dynamics panel."""
from __future__ import annotations
import csv, hashlib, json, os, platform, resource, subprocess, sys, time
from pathlib import Path
import numpy as np
import scipy
ROOT=Path('/home/hclau/quantum_chemistry')
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant,hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.dynamic_sci import solve_sparse_ground_state
from chemistry.budget_sqd.dynamics_proposer import (
    ProbabilityDistribution,build_projected_hamiltonian,coherent_packet_dynamics,
    determinant_ensemble_dynamics,phase_scrambled_dynamics,
    propose_residual_two_hop,static_joint_distribution,
)

INPUT=ROOT/'results/dynamical_sci/k1000_v1/input'
OUT=ROOT/'results/dynamical_sci/k1000_v1/panel'
if OUT.exists(): raise RuntimeError(f'refusing to overwrite {OUT}')
BUDGETS=(100,250,500,1000)
BEAM_SIZE=100
PACKET_SIZE=8
TIMES_AU=(0.1,0.25,0.5,1.0)
DEPHASING_SLICES=4
DEPHASING_TRAJECTORIES=128
SEED=20260927
SOLVE_TOL=1e-9

sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def det_record(d): return {'alpha':int(d.alpha),'beta':int(d.beta)}
def as_float(v): return float(v) if np.isfinite(v) else 'Infinity'
def write_csv(path,rows):
    fields=list(rows[0]) if rows else []
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)

started=time.perf_counter(); rss_before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
recovery=json.loads((INPUT/'recovery_manifest.json').read_text())
core_manifest=json.loads((INPUT/'core_manifest.json').read_text())
system=CanonicalSystem.load(ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
assert system.sha256==recovery['hamiltonian_sha256']==core_manifest['hamiltonian_sha256']
core=tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in core_manifest['determinants'])
coeff=np.asarray(np.load(INPUT/'core_coefficients.npy',allow_pickle=False),dtype=float)
assert len(core)==1000 and coeff.shape==(1000,)
assert hash_determinant_set(core)==recovery['core_hash']
assert ordered_determinant_hash(core)==recovery['ordered_core_hash']
assert abs(float(np.linalg.norm(coeff))-1.0)<1e-12
for d in core: d.validate(system.norb,system.nelec)
core_energy=float(recovery['reconstructed_energy_Eh'])
core_hash=recovery['core_hash']

# A supplies a frozen, nested common external support. All evolution arms
# receive the identical (C,c) and projected H; A is also ranked on this pool.
t0=time.perf_counter()
A=propose_residual_two_hop(core,coeff,core_energy,system.norb,system.nelec,
    system.h1e,system.eri,system.ecore,budget=max(BUDGETS),beam_size=BEAM_SIZE)
arm_a_seconds=time.perf_counter()-t0
print(json.dumps({'stage':'A_residual_two_hop_complete','seconds':arm_a_seconds,
    'novel_candidates':len(A.determinants),'candidate_count':A.candidate_count}),flush=True)
if len(A.determinants)!=max(BUDGETS) or set(A.determinants)&set(core):
    raise RuntimeError('Arm A did not return the frozen number of novel determinants')
basis=core+A.determinants
if len(set(basis))!=len(basis): raise RuntimeError('common propagation basis contains duplicate determinants')
t0=time.perf_counter()
basis,H=build_projected_hamiltonian(basis,system.norb,system.nelec,
    system.h1e,system.eri,system.ecore)
h_build_seconds=time.perf_counter()-t0
print(json.dumps({'stage':'common_projected_H_complete','seconds':h_build_seconds,
    'basis_size':len(basis),'nnz':int(H.nnz)}),flush=True)
index={d:i for i,d in enumerate(basis)}
if basis[:len(core)]!=core: raise RuntimeError('core order changed in common propagation basis')
core_set=set(core)

B=determinant_ensemble_dynamics(core,coeff,basis,H,TIMES_AU,chunk_size=100)
print(json.dumps({'stage':'B_complete','external_mass':float(B.probabilities[len(core):].sum())}),flush=True)
C=coherent_packet_dynamics(core,coeff,basis,H,TIMES_AU,packet_size=PACKET_SIZE)
print(json.dumps({'stage':'C_complete','external_mass':float(C.probabilities[len(core):].sum())}),flush=True)
D=static_joint_distribution(core,coeff)
E_by_time=[]
for j,t in enumerate(TIMES_AU):
    E_by_time.append(phase_scrambled_dynamics(core,coeff,basis,H,t,
        slices=DEPHASING_SLICES,trajectories=DEPHASING_TRAJECTORIES,seed=SEED+j))
E_prob=np.mean([x.probabilities for x in E_by_time],axis=0); E_prob/=E_prob.sum()
E_stderr=None
if all(x.metadata['max_probability_standard_error'] is not None for x in E_by_time):
    E_stderr=float(np.sqrt(sum(x.metadata['max_probability_standard_error']**2 for x in E_by_time))/len(E_by_time))
E=ProbabilityDistribution(basis,E_prob,'E_phase_scrambled',{
    'times':list(TIMES_AU),'slices':DEPHASING_SLICES,
    'trajectories_per_time':DEPHASING_TRAJECTORIES,'total_trajectories':DEPHASING_TRAJECTORIES*len(TIMES_AU),
    'seed':SEED,'dephasing_basis':'joint determinants',
    'max_probability_standard_error':E_stderr,
    'time_aggregation':'uniform mean, matched to B and C'})
print(json.dumps({'stage':'E_complete','external_mass':float(E.probabilities[len(core):].sum()),
    'max_probability_standard_error':E_stderr}),flush=True)

prop_dist={'B_determinant_ensemble':B,'C_coherent_packets':C,'D_static_joint':D,'E_phase_scrambled':E}
proposal_orders={'A_residual_two_hop':list(A.determinants)}
for name,dist in prop_dist.items():
    proposal_orders[name]=[d for d,_ in dist.ranked(exclude=core)[:max(BUDGETS)]]
    if name!='D_static_joint' and len(proposal_orders[name])!=max(BUDGETS):
        raise RuntimeError(f'{name} lacks enough candidate support')

rows=[]
for budget in BUDGETS:
    for arm,ordered in proposal_orders.items():
        additions=ordered[:budget]
        if arm=='D_static_joint':
            # Static |c|^2 samples only determinants already in C; it has no
            # novel support to augment. Preserve the baseline energy exactly.
            rows.append({'arm':arm,'nominal_budget':budget,'actual_novel_count':0,
                'energy_Eh':core_energy,'delta_vs_core_mEh':0.0,
                'selected_space_residual_norm_Eh':float(recovery['reconstructed_selected_residual_norm_Eh']),
                'energy_solve_seconds':0.0,'status':'no_novel_support'})
            continue
        if len(additions)!=budget: raise RuntimeError(f'{arm} returned an incorrect budget')
        selection=[index[d] for d in core]+[index[d] for d in additions]
        projected=H[selection,:][:,selection].tocsr()
        et=time.perf_counter()
        energy,vector,residual=solve_sparse_ground_state(projected,tolerance=SOLVE_TOL)
        rows.append({'arm':arm,'nominal_budget':budget,'actual_novel_count':len(additions),
            'energy_Eh':float(energy),'delta_vs_core_mEh':float((energy-core_energy)*1000.0),
            'selected_space_residual_norm_Eh':float(residual),
            'energy_solve_seconds':time.perf_counter()-et,'status':'ok'})
        print(json.dumps({'stage':'energy_solve','arm':arm,'budget':budget,
            'energy_Eh':float(energy),'residual':float(residual)}),flush=True)

# Compact arm diagnostics and sample/proposal probabilities for independent review.
arm_diagnostics={}
for name,dist in prop_dist.items():
    core_mass=float(sum(p for d,p in zip(dist.determinants,dist.probabilities) if d in core_set))
    arm_diagnostics[name]={'core_hash':core_hash,'core_size':len(core),
        'distribution_basis_size':len(dist.determinants),'probability_sum':float(dist.probabilities.sum()),
        'core_probability_mass':core_mass,'external_probability_mass':float(1.0-core_mass),
        'metadata':dist.metadata,
        'ranked_external_support':[{'determinant':det_record(d),'probability':p}
            for d,p in dist.ranked(exclude=core)[:max(BUDGETS)]],
    }
arm_diagnostics['A_residual_two_hop']={'core_hash':core_hash,'core_size':len(core),
    'direct_residual_norm':A.direct_residual_norm,'beam_size':A.beam_size,
    'candidate_count':A.candidate_count,'ranking_rule':A.ranking_rule,
    'ranked_external_support':[{'determinant':det_record(d),'score':as_float(s)}
        for d,s in zip(A.determinants,A.scores)]}

OUT.mkdir(parents=True)
D_on_basis=np.zeros(len(basis),dtype=float)
D_on_basis[:len(core)]=D.probabilities
np.savez_compressed(OUT/'probability_distributions.npz',
    alpha=np.asarray([d.alpha for d in basis],dtype=np.int64),
    beta=np.asarray([d.beta for d in basis],dtype=np.int64),
    B_determinant_ensemble=B.probabilities,
    C_coherent_packets=C.probabilities,
    D_static_joint=D_on_basis,
    E_phase_scrambled=E.probabilities,
)
write_csv(OUT/'energy_summary.csv',rows)
code_hash=sha(ROOT/'chemistry/budget_sqd/dynamics_proposer.py')
runner_hash=sha(ROOT/'scripts/dynamical_sci/run_k1000_panel.py')
payload={
 'schema_version':1,'status':'EXPLORATORY_K1000_DYNAMICS_PANEL_COMPLETED',
 'system':'2Fe-2S (30e,20o)','core_size':1000,'core_hash':core_hash,
 'ordered_core_hash':recovery['ordered_core_hash'],'coefficient_file_sha256':recovery['coefficient_file_sha256'],
 'hamiltonian_sha256':system.sha256,'core_energy_Eh':core_energy,
 'core_residual_norm_Eh':float(recovery['reconstructed_selected_residual_norm_Eh']),
 'source_branch':recovery['source_branch'],'source_commit':recovery['source_commit'],
 'active_branch':'2fe2s','active_commit':subprocess.run(['git','rev-parse','HEAD'],cwd=ROOT,capture_output=True,text=True,check=True).stdout.strip(),
 'proposal_rule_A':A.ranking_rule,'beam_size_M':BEAM_SIZE,'budgets':list(BUDGETS),
 'common_propagation_support':'K_C core plus the top 1000 residual+two-hop A determinants; fixed identically for B/C/E',
 'propagation_basis_size':len(basis),'propagation_basis_hash':hash_determinant_set(basis),
 'propagation_matrix_nnz':int(H.nnz),'propagation_matrix_build_seconds':h_build_seconds,
 'time_grid_atomic_units':list(TIMES_AU),'time_aggregation':'uniform mean over listed times',
 'arm_controls':{'B':'exact incoherent determinant mixture weighted by |c_i|^2',
                 'C':f'coherent CI packets, deterministic coefficient-magnitude order, packet_size={PACKET_SIZE}',
                 'D':'static joint probabilities |c_i|^2; no novel support',
                 'E':f'determinant-basis phase scrambling, {DEPHASING_SLICES} slices and {DEPHASING_TRAJECTORIES} trajectories per time'},
 'candidate_selection':'ideal-probability ranking (no shot noise) for B/C/E; exact frozen EN score for A',
 'energy_evaluator':'same projected sparse Hamiltonian, eigsh lowest root, tolerance 1e-9; exact fixed basis submatrix for each arm/budget',
 'phase_B_or_full_CAS_oracle_access':False,
 'environment':{'python':sys.version.split()[0],'platform':platform.platform(),'numpy':np.__version__,'scipy':scipy.__version__,
  'MKL_NUM_THREADS':os.environ.get('MKL_NUM_THREADS'),'OPENBLAS_NUM_THREADS':os.environ.get('OPENBLAS_NUM_THREADS'),'OMP_NUM_THREADS':os.environ.get('OMP_NUM_THREADS')},
 'command':'nohup env MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/hclau/quantum_chemistry/.venv/bin/python -u scripts/dynamical_sci/run_k1000_panel.py',
 'input_hashes':{'core_manifest_sha256':sha(INPUT/'core_manifest.json'),'recovery_manifest_sha256':sha(INPUT/'recovery_manifest.json'),
  'coefficients_npy_sha256':sha(INPUT/'core_coefficients.npy'),'dynamics_proposer_sha256':code_hash,'runner_sha256':runner_hash},
 'resources':{'wall_seconds':time.perf_counter()-started,'peak_rss_bytes_linux':int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),
  'rss_before_bytes_linux':int(rss_before*1024),'residual_two_hop_seconds':arm_a_seconds},
 'arm_diagnostics':arm_diagnostics,'energy_rows':rows,
 'limitations':['Projected propagation is exact only within the declared 2000-determinant common support, not full-CAS.',
  'E is a finite-trajectory estimate; its reported maximum marginal-probability standard error should be considered.',
  'D has no support outside the initial SCI core and therefore returns no novel determinants.',
  'This is an exploratory fixed-time panel; time-grid or packet-size tuning would require a separately frozen confirmatory protocol.']}
(OUT/'summary.json').write_text(json.dumps(payload,indent=2,sort_keys=True,allow_nan=False)+'\n')
md=['# K_C=1000 exact/Krylov dynamics panel','',
    'Exploratory projected-space experiment using the recovered frozen K_C=1000 state. No quantum circuit, provider call, Phase-B data, or full-CAS oracle was used. All evolution arms share the same 2000-determinant support and start from the same state.','',
    f'- Core hash: `{core_hash}`','- Hamiltonian SHA-256: `'+system.sha256+'`',
    f'- Time grid (atomic units): `{list(TIMES_AU)}`; probabilities are uniformly averaged over times.','',
    '| Arm | Nominal B | New determinants | Energy (Eh) | Δ vs core (mEh) | Solver residual | Status |','|---|---:|---:|---:|---:|---:|---|']
for r in rows:
    md.append(f"| {r['arm']} | {r['nominal_budget']} | {r['actual_novel_count']} | {r['energy_Eh']:.12f} | {r['delta_vs_core_mEh']:.6f} | {r['selected_space_residual_norm_Eh']:.3e} | {r['status']} |")
md += ['', '## Interpretation controls','',
 'Arm A is the exact signed residual plus bounded two-hop EN comparator (M=100). B is the exact incoherent determinant mixture. C keeps coherence within groups of eight CI references. D uses the exact static joint |c|² distribution and cannot add support beyond the core. E phase-scrambles determinant-basis phases between four evolution slices; it uses 128 random-phase trajectories per time point.', '',
 'Dynamic supports are selected by exact probability rank within the common A-generated candidate pool, an ideal-sample upper-bound analysis with no finite shot noise. The E distribution is Monte Carlo estimated; inspect its standard-error field in `summary.json`. This fixed-time run is exploratory, not a preregistered confirmatory result.', '',
 'The computation is exact/Krylov propagation under the sparse Hamiltonian projected into the shared 2000-state basis. It does not represent full-CAS evolution.']
(OUT/'REPORT.md').write_text('\n'.join(md)+'\n')
print(json.dumps({'status':payload['status'],'output':str(OUT),'rows':len(rows),
 'arm_a_seconds':arm_a_seconds,'matrix_nnz':int(H.nnz),'wall_seconds':payload['resources']['wall_seconds']},indent=2))
