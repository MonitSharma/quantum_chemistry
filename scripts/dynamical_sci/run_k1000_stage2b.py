#!/usr/bin/env python3
"""Resumable exploratory K_C=1000 Stage 2b expanded-candidate panel."""
from __future__ import annotations
import argparse, csv, hashlib, json, os, platform, resource, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import scipy
from scipy.sparse import load_npz, save_npz
ROOT=Path('/home/hclau/quantum_chemistry'); sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.dynamic_sci import solve_sparse_ground_state
from chemistry.budget_sqd.dynamics_proposer import (ProbabilityDistribution, ClassicalTwoHopResult,
    build_projected_hamiltonian, coherent_packet_dynamics, determinant_ensemble_dynamics,
    phase_scrambled_dynamics, propose_residual_two_hop)
from chemistry.budget_sqd.stage2b import a_rank_diagnostics, hybrid_union, probability_diagnostics, support_overlap

BASE=ROOT/'results/dynamical_sci/k1000_stage2b'; INPUT=ROOT/'results/dynamical_sci/k1000_v1/input'
EXPECTED={'core_hash':'b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81',
'ordered_core_hash':'194eee3e31c832c95c843eb963142a756f2252e414cce597877c48cf02d7272c',
'hamiltonian_sha256':'60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba'}
FULL_B=(100,250,500,1000); FULL_T=(0.1,0.25,0.5,1.0); FULL_R=(2,4,8)
SEED=20260927; SLICES=4; TRAJECTORIES=128; SOLVE_TOL=1e-9; RESIDUAL_LIMIT=2e-8; BEAM=100

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def stamp(): return datetime.now(timezone.utc).isoformat()
def keytime(t): return str(t).replace('.','p')
def det_record(d): return {'alpha':int(d.alpha),'beta':int(d.beta)}
def write_csv(path,rows):
    if not rows: Path(path).write_text(''); return
    fields=[]
    for row in rows:
        for k in row:
            if k not in fields: fields.append(k)
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
def dumpj(path,obj): Path(path).write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')
def progress(out,stage,**kw):
    d={'updated_utc':stamp(),'stage':stage,**kw}; dumpj(out/'progress.json',d)
    print(json.dumps(d),flush=True)
def load_or_compute_distribution(out,name,basis,builder,identity):
    pd=out/'probabilities'; pd.mkdir(exist_ok=True)
    stem=name.replace(':','_').replace('.','p'); arrpath=pd/(stem+'.npz'); metapath=pd/(stem+'.json')
    if arrpath.exists() and metapath.exists():
        meta=json.loads(metapath.read_text())
        if meta.get('identity')!=identity or meta.get('ordered_basis_hash')!=ordered_determinant_hash(basis):
            raise RuntimeError(f'checkpoint identity mismatch: {name}')
        p=np.load(arrpath,allow_pickle=False)['p']
        return ProbabilityDistribution(tuple(basis),p,meta['arm'],meta['metadata']),float(meta['wall_seconds']),True
    t0=time.perf_counter(); dist=builder(); elapsed=time.perf_counter()-t0
    if tuple(dist.determinants)!=tuple(basis): raise RuntimeError(f'{name} changed common basis/order')
    np.savez_compressed(arrpath,p=np.asarray(dist.probabilities,dtype=np.float64))
    dumpj(metapath,{'identity':identity,'ordered_basis_hash':ordered_determinant_hash(basis),'arm':dist.arm,'metadata':dist.metadata,'wall_seconds':elapsed})
    return dist,elapsed,False

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--preflight',action='store_true'); args=ap.parse_args()
    pre=args.preflight; out=(BASE/'preflight') if pre else BASE
    out.mkdir(parents=True,exist_ok=True)
    budgets=(10,20) if pre else FULL_B; times=(0.25,) if pre else FULL_T; packets=(2,8) if pre else FULL_R
    L=100 if pre else 10000; E_TRAJ=4 if pre else TRAJECTORIES
    protocol={'status':'EXPLORATORY_K1000_STAGE2B_EXPANDED_CANDIDATE_PANEL','preflight':pre,
      'frozen_core_size':1000,'L_arm_A_candidate_pool':L,'beam_size':BEAM,'budgets':budgets,'times_au':times,
      'packet_sizes':packets,'phase_scrambled_slices':SLICES,'phase_scrambled_trajectories_per_time':E_TRAJ,
      'seed':SEED,'solver_tolerance':SOLVE_TOL,'residual_acceptance_limit_Eh':RESIDUAL_LIMIT,
      'common_basis':'frozen 1000 core + top L Arm A residual/two-hop candidates',
      'limitations':['Exploratory, not confirmatory.','Propagation is exact only within the common projected basis.','The universe is generated from Arm A top L; dynamics cannot discover outside that classical-generated universe.','No Phase-B/full-CAS oracle, quantum hardware, cloud, provider API, or emulator is accessed.']}
    dumpj(out/'protocol.json',protocol)
    started=time.perf_counter(); rss_before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rec=json.loads((INPUT/'recovery_manifest.json').read_text()); cm=json.loads((INPUT/'core_manifest.json').read_text())
    sysm=CanonicalSystem.load(ROOT/'results/fe2s2_classical/fe2s2_40q_rhf_basis.npz')
    core=tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in cm['determinants'])
    coeff=np.asarray(np.load(INPUT/'core_coefficients.npy',allow_pickle=False),dtype=float)
    checks={'core_size':len(core),'core_hash':hash_determinant_set(core),'ordered_core_hash':ordered_determinant_hash(core),
      'hamiltonian_sha256':sysm.sha256,'energy_Eh':float(rec['reconstructed_energy_Eh']),
      'coefficient_norm':float(np.linalg.norm(coeff)),'coefficient_file_sha256':sha(INPUT/'core_coefficients.npy')}
    if len(core)!=1000 or coeff.shape!=(1000,) or checks['core_hash']!=EXPECTED['core_hash'] or checks['ordered_core_hash']!=EXPECTED['ordered_core_hash'] or sysm.sha256!=EXPECTED['hamiltonian_sha256']:
        raise RuntimeError(f'frozen-input validation failed: {checks}')
    if not np.isclose(checks['coefficient_norm'],1,atol=1e-12): raise RuntimeError('frozen coefficient norm failed')
    if checks['coefficient_file_sha256']!=rec['coefficient_file_sha256']: raise RuntimeError('coefficient file hash differs from recovery manifest')
    for d in core: d.validate(sysm.norb,sysm.nelec)
    core_energy=checks['energy_Eh']; core_hash=checks['core_hash']; progress(out,'frozen_inputs_validated',checks=checks)

    cp=out/'cache'; cp.mkdir(exist_ok=True)
    a_path=cp/'arm_a_top_L.json'; a_t0=time.perf_counter()
    proposer_hash=sha(ROOT/'chemistry/budget_sqd/dynamics_proposer.py')
    runner_hash=sha(__file__)
    identity=hashlib.sha256(json.dumps({'input':checks,'proposer':proposer_hash,'L':L,'beam':BEAM},sort_keys=True).encode()).hexdigest()
    if a_path.exists():
        ad=json.loads(a_path.read_text())
        if ad['identity']!=identity: raise RuntimeError('cached Arm A identity mismatch')
        adet=tuple(Determinant(int(x['alpha']),int(x['beta'])) for x in ad['determinants']); ascores=np.asarray(ad['scores'],float)
        A=ClassicalTwoHopResult(adet,ascores,float(ad['direct_residual_norm']),int(ad['beam_size']),int(ad['candidate_count']),ad['ranking_rule'])
        a_seconds=float(ad['wall_seconds']); a_reused=True
    else:
        A=propose_residual_two_hop(core,coeff,core_energy,sysm.norb,sysm.nelec,sysm.h1e,sysm.eri,sysm.ecore,budget=L,beam_size=BEAM)
        a_seconds=time.perf_counter()-a_t0; a_reused=False
        if len(A.determinants)!=L or len(set(A.determinants))!=L or set(A.determinants)&set(core): raise RuntimeError('Arm A did not return L unique novel candidates')
        dumpj(a_path,{'identity':identity,'wall_seconds':a_seconds,'direct_residual_norm':A.direct_residual_norm,'beam_size':A.beam_size,'candidate_count':A.candidate_count,'ranking_rule':A.ranking_rule,'determinants':[det_record(d) for d in A.determinants],'scores':[float(x) for x in A.scores]})
    if len(A.determinants)!=L: raise RuntimeError('cached A list has incorrect length')
    basis=core+A.determinants
    if len(set(basis))!=1000+L: raise RuntimeError('common propagation basis cardinality mismatch')
    for d in basis: d.validate(sysm.norb,sysm.nelec)
    basis_hash=hash_determinant_set(basis); ordered_hash=ordered_determinant_hash(basis)
    np.savez_compressed(cp/'common_basis.npz',alpha=np.asarray([d.alpha for d in basis],dtype=np.int64),beta=np.asarray([d.beta for d in basis],dtype=np.int64))
    progress(out,'arm_a_candidate_pool_ready',L=L,candidate_count=A.candidate_count,seconds=a_seconds,reused=a_reused,basis_size=len(basis),set_hash=basis_hash,ordered_hash=ordered_hash)
    hpath=cp/'projected_hamiltonian.npz'; hmeta=cp/'projected_hamiltonian.json'; h0=time.perf_counter()
    if hpath.exists() and hmeta.exists():
        hm=json.loads(hmeta.read_text())
        if hm.get('identity')!=identity or hm.get('ordered_basis_hash')!=ordered_hash: raise RuntimeError('cached Hamiltonian identity mismatch')
        from scipy.sparse import load_npz
        H=load_npz(hpath).tocsr(); h_seconds=float(hm['wall_seconds']); h_reused=True
    else:
        _,H=build_projected_hamiltonian(basis,sysm.norb,sysm.nelec,sysm.h1e,sysm.eri,sysm.ecore)
        h_seconds=time.perf_counter()-h0; save_npz(hpath,H,compressed=True); h_reused=False
        dumpj(hmeta,{'identity':identity,'ordered_basis_hash':ordered_hash,'wall_seconds':h_seconds,'nnz':int(H.nnz),'shape':list(H.shape)})
    if H.shape!=(len(basis),len(basis)): raise RuntimeError('projected H shape mismatch')
    progress(out,'common_hamiltonian_ready',seconds=h_seconds,reused=h_reused,nnz=int(H.nnz),shape=list(H.shape),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    index={d:i for i,d in enumerate(basis)}; core_set=set(core); a_rank={d:i+1 for i,d in enumerate(A.determinants)}
    dists={}; prop_times={}; prop_identity=identity+':'+ordered_hash
    for t in times:
        tk=keytime(t)
        name=f'B:t{tk}'; dts,secs,reused=load_or_compute_distribution(out,name,basis,lambda t=t:determinant_ensemble_dynamics(core,coeff,basis,H,[t],chunk_size=16),prop_identity)
        dists[name]=dts; prop_times[name]=secs; progress(out,'distribution_ready',configuration=name,seconds=secs,reused=reused)
        for r in packets:
            name=f'C:t{tk}:r{r}'; dts,secs,reused=load_or_compute_distribution(out,name,basis,lambda t=t,r=r:coherent_packet_dynamics(core,coeff,basis,H,[t],packet_size=r),prop_identity)
            dists[name]=dts; prop_times[name]=secs; progress(out,'distribution_ready',configuration=name,seconds=secs,reused=reused)
        name=f'E:t{tk}'; dts,secs,reused=load_or_compute_distribution(out,name,basis,lambda t=t:phase_scrambled_dynamics(core,coeff,basis,H,t,slices=SLICES,trajectories=E_TRAJ,seed=SEED+int(round(t*1000))),prop_identity)
        dists[name]=dts; prop_times[name]=secs; progress(out,'distribution_ready',configuration=name,seconds=secs,reused=reused)
    # Deterministic A-ranked distributions used for matching/support comparisons.
    A_by_B={b:list(A.determinants[:b]) for b in budgets}
    energies=[]; selected_records=[]; rank_rows=[]; overlap_rows=[]; prob_rows=[]; contrast_rows=[]; union_rows=[]
    ecache=cp/'energies'; ecache.mkdir(exist_ok=True)
    def eval_energy(label,budget,dets,configuration):
        if len(dets)!=budget or len(set(dets))!=budget or set(dets)&core_set: raise RuntimeError(f'invalid selected support {label} B={budget}')
        ekey=f'{label}_{configuration}_B{budget}'.replace(':','_').replace('.','p'); ep=ecache/(ekey+'.json')
        if ep.exists():
            row=json.loads(ep.read_text()); return row
        select=[index[d] for d in core]+[index[d] for d in dets]
        block=H[select,:][:,select].tocsr(); et=time.perf_counter(); energy,vec,resid=solve_sparse_ground_state(block,tolerance=SOLVE_TOL); elapsed=time.perf_counter()-et
        if not np.isfinite(resid) or resid>RESIDUAL_LIMIT: raise RuntimeError(f'eigensolver residual {resid:g} exceeds {RESIDUAL_LIMIT:g}')
        row={'arm':label,'configuration':configuration,'nominal_B':budget,'actual_novel_count':len(dets),'energy_Eh':float(energy),'gain_vs_core_mEh':float((core_energy-energy)*1000),'solver_residual_Eh':float(resid),'solve_seconds':elapsed,'status':'ok'}
        dumpj(ep,row); return row
    # Arm A selected-subspace energy is independent of time and packet size.
    a_energy={}
    for b in budgets:
        row=eval_energy('A_residual_two_hop',b,A_by_B[b],'static'); a_energy[b]=row; energies.append(row); progress(out,'energy_row',**row)
    # Per-time/per-packet dynamics energies, rankings, ranks, and overlaps.
    for t in times:
        tk=keytime(t); bdist=dists[f'B:t{tk}']; edist=dists[f'E:t{tk}']
        dynamic_orders={'B':bdist.ranked(exclude=core_set),'E':edist.ranked(exclude=core_set)}
        for r in packets:
            cdist=dists[f'C:t{tk}:r{r}']; dynamic_orders['C']=cdist.ranked(exclude=core_set)
            for arm,dist in [('B',bdist),('C',cdist),('E',edist)]:
                pr=probability_diagnostics(dist,core); prob_rows.append({'arm':arm,'time_au':t,'packet_size':r if arm=='C' else '',**pr,**{k:v for k,v in dist.metadata.items() if k in ('max_probability_standard_error','trajectories','slices','seed')}})
            for b in budgets:
                a_sel=A_by_B[b]; selected_by={'A':a_sel}
                arm_rows={}
                for arm in ('B','C','E'):
                    ordered=dynamic_orders[arm]; chosen=ordered[:b]
                    if len(chosen)!=b: raise RuntimeError(f'{arm} candidate ranking shorter than B')
                    dets=[d for d,p in chosen]; cfg=f't{tk}' + (f'_r{r}' if arm=='C' else '')
                    erow=eval_energy(arm,b,dets,cfg); energies.append(erow); arm_rows[arm]=erow; selected_by[arm]=dets
                    rr=a_rank_diagnostics(chosen,a_rank,b,set(A_by_B[b])); rank_rows.append({'arm':arm,'time_au':t,'packet_size':r if arm=='C' else '', 'B':b,**rr})
                    for pos,(d,p) in enumerate(chosen,1):
                        selected_records.append({'arm':arm,'time_au':t,'packet_size':r if arm=='C' else '', 'B':b,'dynamic_rank':pos,'alpha':d.alpha,'beta':d.beta,'probability':p,'A_rank':a_rank[d],'in_A_top_B':d in set(A_by_B[b]),'in_A_top_1000':a_rank[d]<=1000,'in_A_top_5000':a_rank[d]<=5000})
                for arm in ('B','C','E'):
                    ov=support_overlap(a_sel,selected_by[arm]); overlap_rows.append({'left':'A','right':arm,'time_au':t,'packet_size':r if arm=='C' else '', 'B':b,**ov})
                for left,right in [('B','C'),('C','E')]:
                    ov=support_overlap(selected_by[left],selected_by[right]); overlap_rows.append({'left':left,'right':right,'time_au':t,'packet_size':r if 'C' in (left,right) else '', 'B':b,**ov})
                c_row=arm_rows['C']; contrasts=[]
                for ref in ('A','B','E'):
                    x=c_row['gain_vs_core_mEh']-((a_energy[b] if ref=='A' else arm_rows[ref])['gain_vs_core_mEh'])
                    cr={'contrast':{'A':'X_dyn_C_minus_A','B':'X_coh_C_minus_B','E':'X_phase_C_minus_E'}[ref], 'B':b,'time_au':t,'packet_size':r,'value_mEh':float(x)}
                    contrasts.append(cr); contrast_rows.append(cr)
                union,origins=hybrid_union(A.determinants,dynamic_orders['C'] and [d for d,p in dynamic_orders['C']],b)
                urow=eval_energy('AC_union_50_50',b,list(union),f't{tk}_r{r}'); energies.append(urow)
                origin_counts={'A_unique_origin_count':sum(x.startswith('A') for x in origins),'C_unique_origin_count':sum(x.startswith('C') for x in origins)}
                xunion=urow['gain_vs_core_mEh']-a_energy[b]['gain_vs_core_mEh']
                ur={'B':b,'time_au':t,'packet_size':r,'X_union_mEh':float(xunion),**origin_counts,'shared_support_with_C_ranked':len(set(union)&set(d for d,p in dynamic_orders['C'][:b]))}
                union_rows.append(ur); contrast_rows.append({'contrast':'X_union_AC_union_minus_A','B':b,'time_au':t,'packet_size':r,'value_mEh':float(xunion)})
                # Persist hybrid selected support too, for exact auditability.
                for pos,(d,origin) in enumerate(zip(union,origins),1):
                    selected_records.append({'arm':'AC_union_50_50','time_au':t,'packet_size':r,'B':b,'dynamic_rank':pos,'alpha':d.alpha,'beta':d.beta,'probability':'','A_rank':a_rank.get(d,''),'in_A_top_B':d in set(A_by_B[b]),'in_A_top_1000':a_rank.get(d,10001)<=1000,'in_A_top_5000':a_rank.get(d,10001)<=5000,'origin':origin})
                progress(out,'configuration_budget_complete',time_au=t,packet_size=r,B=b)
            dynamic_orders.pop('C',None)
    # Persist completed distributions under compressed arrays plus stable common determinant order.
    pfile=out/'probability_distributions.npz'; pdict={'alpha':np.asarray([d.alpha for d in basis],np.int64),'beta':np.asarray([d.beta for d in basis],np.int64)}
    for name,dist in dists.items(): pdict[name.replace(':','_').replace('.','p')]=np.asarray(dist.probabilities,dtype=np.float64)
    np.savez_compressed(pfile,**pdict)
    write_csv(out/'energy_results.csv',energies); write_csv(out/'contrasts.csv',contrast_rows); write_csv(out/'support_overlap.csv',overlap_rows); write_csv(out/'a_rank_diagnostics.csv',rank_rows); write_csv(out/'selected_determinants.csv',selected_records); write_csv(out/'probability_diagnostics.csv',prob_rows); write_csv(out/'hybrid_diagnostics.csv',union_rows)
    resources={'arm_a_candidate_generation_seconds':a_seconds,'arm_a_candidate_count':A.candidate_count,'arm_a_pool_L':L,'beam_size':BEAM,'matrix_build_seconds':h_seconds,'matrix_build_reused':h_reused,'sparse_hamiltonian_nnz':int(H.nnz),'basis_size':len(basis),'propagation_seconds_by_configuration':prop_times,'total_wall_seconds':time.perf_counter()-started,'peak_rss_bytes':int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),'rss_before_bytes':int(rss_before*1024),'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__,'platform':platform.platform(),'threads':{k:os.environ.get(k) for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS')}}
    dumpj(out/'resource_summary.json',resources)
    # Interpretation counts across the complete frozen grid; no best-time selection.
    by={}
    for c in contrast_rows:
        by.setdefault(c['contrast'],[]).append(c)
    c_dyn=[x for x in by.get('X_dyn_C_minus_A',[])]; c_coh=[x for x in by.get('X_coh_C_minus_B',[])]; c_phase=[x for x in by.get('X_phase_C_minus_E',[])]; c_union=[x for x in by.get('X_union_AC_union_minus_A',[])]
    lines=['# Stage 2b: expanded-candidate dynamics at K_C=1000','',f"Status: `{protocol['status']}`. This is exploratory, not confirmatory. No quantum hardware or Phase-B/full-CAS oracle was used.",'',f"- Frozen core hash: `{core_hash}`",f"- Hamiltonian SHA256: `{sysm.sha256}`",f"- Propagation support: {len(core)} frozen core + top {L} Arm A candidates = {len(basis)} determinants.",f"- Ordered basis hash: `{ordered_hash}`",f"- Set basis hash: `{basis_hash}`",f"- Projected H: {H.nnz:,} nonzeros.",'', '## Frozen-grid outcomes','',f"- C vs A positive cells: {sum(x['value_mEh']>0 for x in c_dyn)}/{len(c_dyn)}; C vs B positive: {sum(x['value_mEh']>0 for x in c_coh)}/{len(c_coh)}; C vs E positive: {sum(x['value_mEh']>0 for x in c_phase)}/{len(c_phase)}; union vs A positive: {sum(x['value_mEh']>0 for x in c_union)}/{len(c_union)}.",'','These counts summarize every requested time, packet size, and budget; no best-time selection is used. See `contrasts.csv` for the complete grid and values (mEh).','', '| B | t (a.u.) | packet | X_dyn C−A | X_coh C−B | X_phase C−E | X_union−A |','|---:|---:|---:|---:|---:|---:|---:|']
    con={(x['contrast'],x['B'],x['time_au'],x['packet_size']):x['value_mEh'] for x in contrast_rows}
    for b in budgets:
      for t in times:
       for r in packets:
        lines.append(f"| {b} | {t:g} | {r} | {con.get(('X_dyn_C_minus_A',b,t,r),float('nan')):+.6f} | {con.get(('X_coh_C_minus_B',b,t,r),float('nan')):+.6f} | {con.get(('X_phase_C_minus_E',b,t,r),float('nan')):+.6f} | {con.get(('X_union_AC_union_minus_A',b,t,r),float('nan')):+.6f} |")
    def repeated(rows):
      # A repeated signal requires positive at >=2 times and >=2 packet sizes at a budget.
      result=[]
      for b in budgets:
        cells=[x for x in rows if x['B']==b]
        positive=[x for x in cells if x['value_mEh']>0]
        if len({x['time_au'] for x in positive})>=2 and len({x['packet_size'] for x in positive})>=2: result.append(b)
      return result
    lines += ['', '## Scientific interpretation','',f"1. Coherent C beats residual+two-hop A at more than one time and packet size for budgets: `{repeated(c_dyn)}`.",f"2. Coherent C beats incoherent B repeatedly at budgets: `{repeated(c_coh)}`.",f"3. Coherent C beats phase-scrambled E repeatedly at budgets: `{repeated(c_phase)}`.",f"4. C-selected classical-tail ranks are in `a_rank_diagnostics.csv`; individual alpha/beta bitstrings and A-ranks are in `selected_determinants.csv`.",f"5. The 50/50 hybrid beats A in {sum(x['value_mEh']>0 for x in c_union)}/{len(c_union)} cells. Hybrid provenance counts are in `hybrid_diagnostics.csv`.", '', 'An isolated positive cell is not evidence of a robust coherence mechanism. Tail promotion is meaningful only when accompanied by lower variational energy; complementarity is assessed separately by the fixed-budget A+C union.', '', '## Scope limitation','', 'The propagation universe is constructed from the top L candidates generated by Arm A. The experiment tests whether dynamics can promote useful candidates from deeper within this broad classical-generated pool. It cannot establish discovery outside the classical-generated universe, and it is not full-CAS propagation.', '', '## Runtime and reproducibility','',f"Total wall time: {resources['total_wall_seconds']:.1f} s; peak RSS: {resources['peak_rss_bytes']/1e9:.3f} GB. Arm A candidate generation: {a_seconds:.1f} s; projected-H build: {h_seconds:.1f} s; matrix nnz: {H.nnz:,}.",'','The protocol, environment, file hashes, and checkpoints are recorded in `protocol.json`, `summary.json`, `resource_summary.json`, and `probabilities/`. The runner resumes from cached Arm A, sparse-H, probability, and energy checkpoints. No Stage 2b results are overwritten on purpose.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    summary={'status':'EXPLORATORY_K1000_STAGE2B_PREFLIGHT_PASSED' if pre else 'EXPLORATORY_K1000_STAGE2B_EXPANDED_CANDIDATE_PANEL_COMPLETED','checks':checks,'protocol':protocol,'basis_size':len(basis),'basis_hash':basis_hash,'ordered_basis_hash':ordered_hash,'hamiltonian_nnz':int(H.nnz),'energy_rows':len(energies),'contrast_rows':len(contrast_rows),'rank_rows':len(rank_rows),'selected_determinant_rows':len(selected_records),'resources':resources,'outputs':sorted(p.name for p in out.iterdir())}
    dumpj(out/'summary.json',summary); progress(out,summary['status'],summary=summary)
    print(json.dumps({'status':summary['status'],'output':str(out),'basis_size':len(basis),'wall_seconds':resources['total_wall_seconds'],'peak_rss_bytes':resources['peak_rss_bytes']},indent=2),flush=True)

if __name__=='__main__': main()
