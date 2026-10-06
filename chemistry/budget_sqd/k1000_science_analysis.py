"""Primary, replication and descriptive analysis for frozen K=1000 results."""
from __future__ import annotations
import itertools,json,math
from pathlib import Path
from typing import Iterable
import numpy as np
from scipy.stats import t as student_t

from .k1000_science_runner import (BUDGETS,FAMILIES,PRIMARY,REPLICATION,SEEDS,
    CORE_HASH,HAMILTONIAN_HASH,validate_proposal_freeze)
from .determinants import Determinant

FAMILY_LABELS={'sector_random':'Sector random','matched-feature-spin-swap-v1':'Feature spin-swap',
 'ordinary-half-space-v1':'Ordinary half-space','matched-feature-dephased-givens-v1':'Dephased Givens','RC-HSQD-v1':'RC-HSQD-v1'}
FEATURE='matched-feature-spin-swap-v1'; DEPHASED='matched-feature-dephased-givens-v1'; RC='RC-HSQD-v1'
ZERO_TOL_EH=1e-12

def _stats(values:Iterable[float])->dict:
    a=np.asarray(list(values),dtype=float); n=len(a)
    if not n: raise ValueError('statistics require at least one observation')
    mean=float(np.mean(a)); sd=float(np.std(a,ddof=1)) if n>1 else None
    ci=None
    if n>1:
        half=float(student_t.ppf(.975,n-1)*sd/math.sqrt(n)); ci=[mean-half,mean+half]
    return {'n':n,'values':a.tolist(),'mean':mean,'sample_sd':sd,'median':float(np.median(a)),
        'min':float(a.min()),'max':float(a.max()),'positive':int(np.sum(a>ZERO_TOL_EH)),
        'zero_within_1e-12_Eh':int(np.sum(np.abs(a)<=ZERO_TOL_EH)),
        'negative':int(np.sum(a< -ZERO_TOL_EH)),'ci95_mean_t':ci}

def load_validated_rows(science:Path)->tuple[dict,dict]:
    freeze=json.loads((science/'proposal_freeze.json').read_text()); validate_proposal_freeze(freeze)
    if freeze['core_hash']!=CORE_HASH or freeze['hamiltonian_sha256']!=HAMILTONIAN_HASH: raise ValueError('frozen input hash mismatch')
    core=json.loads((science/'core_manifest.json').read_text())
    if core['core_hash']!=CORE_HASH or core['hamiltonian_sha256']!=HAMILTONIAN_HASH: raise ValueError('core manifest hash mismatch')
    rows={}
    for seed in SEEDS:
      for family in FAMILIES:
       for b in BUDGETS:
        path=science/'rows'/str(seed)/family/f'B{b}.json'
        if not path.exists(): raise ValueError(f'missing science result row {seed}/{family}/B{b}')
        row=json.loads(path.read_text())
        if (row.get('seed'),row.get('proposer'),row.get('requested_B'))!=(seed,family,b): raise ValueError(f'row identity mismatch: {path}')
        frozen=next(x for x in freeze['frozen_rows'] if (x['seed'],x['proposer'],x['requested_B'])==(seed,family,b))
        if row.get('additions_hash')!=frozen['additions_hash'] or row.get('ordered_additions_hash')!=frozen['ordered_additions_hash']:
            raise ValueError(f'result consumed a different support: {path}')
        if row.get('backend')!='csr_numba' or row.get('solver_tolerance')!=1e-9: raise ValueError(f'solver provenance mismatch: {path}')
        if not row.get('converged') or row.get('residual_norm_Eh',float('inf'))>1e-9: raise ValueError(f'rejected solver row cannot enter summaries: {path}')
        if row.get('core_hash')!=CORE_HASH or row.get('feature_hash')!=freeze['feature_hash']: raise ValueError(f'input provenance mismatch: {path}')
        rows[(seed,family,b)]=row
    if len(rows)!=200: raise ValueError(f'expected 200 result rows, got {len(rows)}')
    return freeze,rows

def _panel(science:Path,rows:dict,seeds:tuple[int,...])->dict:
    data=[]
    for b in BUDGETS:
        byseed={}
        for seed in seeds:
            gains={family:float(rows[(seed,family,b)]['G_Eh']) for family in FAMILIES}
            gc=max(gains[FEATURE],gains[DEPHASED]); xq=gains[RC]-gc; xcoh=gains[RC]-gains[DEPHASED]
            byseed[str(seed)]={'G_by_method_Eh':gains,'G_C_Eh':gc,'X_Q_Eh':xq,'X_coh_Eh':xcoh}
        method_stats={f:_stats(bys['G_by_method_Eh'][f] for bys in byseed.values()) for f in FAMILIES}
        xqstats=_stats(x['X_Q_Eh'] for x in byseed.values()); xcstats=_stats(x['X_coh_Eh'] for x in byseed.values())
        data.append({'B':b,'by_seed':byseed,'G_statistics_Eh':method_stats,'X_Q_statistics_Eh':xqstats,'X_coh_statistics_Eh':xcstats})
    return {'panel':'primary' if seeds==PRIMARY else ('replication' if seeds==REPLICATION else 'combined_descriptive'),
        'seeds':list(seeds),'budgets':data,'paired_contrasts':{'X_Q(seed,B)':'G_RC(seed,B)-max(G_feature(seed,B),G_dephased(seed,B))',
            'X_coh(seed,B)':'G_RC(seed,B)-G_dephased(seed,B)'},'all_rows_require_residual_le_1e-9_Eh':True,
        'zero_sign_threshold_Eh':ZERO_TOL_EH}

def build_summaries(science:Path)->dict:
    freeze,rows=load_validated_rows(science)
    primary=_panel(science,rows,PRIMARY); replication=_panel(science,rows,REPLICATION); combined=_panel(science,rows,SEEDS)
    paired={'schema_version':1,'primary':primary,'replication':replication,'combined_descriptive':combined,
        'paired_seed_level_calculation':True,'independent_error_propagation_used':False}
    return {'freeze':freeze,'rows':rows,'primary':primary,'replication':replication,'combined':combined,'paired':paired}

def support_diagnostics(science:Path,freeze:dict)->dict:
    corep=json.loads((science/'core_manifest.json').read_text())['determinants']
    core_a=np.asarray([int(x['alpha']) for x in corep],dtype=np.uint32); core_b=np.asarray([int(x['beta']) for x in corep],dtype=np.uint32)
    results=[]; pairwise=[]; reuse=[]
    for b in BUDGETS:
        sets={}
        for seed in SEEDS:
            for family in FAMILIES:
                f=science/'decoded_supports'/str(seed)/family/f'B{b}.json'
                items=json.loads(f.read_text())['additions']; s={(int(x['alpha']),int(x['beta'])) for x in items}; sets[(seed,family)]=s
                results.append({'seed':seed,'panel':'primary' if seed in PRIMARY else 'replication','proposer':family,'B':b,
                    'support_size':len(s),'unique_alpha':len(set(x[0] for x in s)),'unique_beta':len(set(x[1] for x in s)),
                    'pairs_considered':json.loads(f.read_text())['pairs_considered']})
        for seed in SEEDS:
            for fa,fb in itertools.combinations(FAMILIES,2):
                a=sets[(seed,fa)]; bset=sets[(seed,fb)]; union=a|bset
                pairwise.append({'seed':seed,'B':b,'family_a':fa,'family_b':fb,
                    'intersection':len(a&bset),'jaccard':len(a&bset)/len(union) if union else 1.0})
        for family in FAMILIES:
            for s1,s2 in itertools.combinations(SEEDS,2):
                a=sets[(s1,family)]; c=sets[(s2,family)]; union=a|c
                reuse.append({'B':b,'proposer':family,'seed_a':s1,'seed_b':s2,'intersection':len(a&c),
                    'jaccard':len(a&c)/len(union) if union else 1.0})
    # Core-nearest excitation rank distribution for each B=1000 support; rank 0 is absent by novelty rule.
    ranks=[]
    for seed in SEEDS:
      for family in FAMILIES:
        items=json.loads((science/'decoded_supports'/str(seed)/family/'B1000.json').read_text())['additions']
        hist={}
        for item in items:
            da=np.bitwise_xor(core_a,np.uint32(item['alpha'])); db=np.bitwise_xor(core_b,np.uint32(item['beta']))
            # The determinant excitation rank is half the total occupied-bit difference.
            vals=(np.unpackbits(da.view(np.uint8)).reshape(len(core_a),4,8).sum(axis=(1,2))+
                  np.unpackbits(db.view(np.uint8)).reshape(len(core_b),4,8).sum(axis=(1,2)))//2
            rank=int(vals.min()); hist[rank]=hist.get(rank,0)+1
        ranks.append({'seed':seed,'proposer':family,'B':1000,'minimum_excitation_rank_histogram':{str(k):v for k,v in sorted(hist.items())}})
    def summarize_jaccard(rows):
        a=np.array([x['jaccard'] for x in rows],float); return {'n':len(a),'mean':float(a.mean()),'median':float(np.median(a)),'min':float(a.min()),'max':float(a.max())}
    stream_resources=[json.loads(p.read_text()) for p in (science/'proposal_resources').glob('*.json')]
    proposal_diversity=[{'seed':s['seed'],'proposer':fam,'samples_per_spin':512,
        'unique_alpha_samples':v['unique_alpha'],'unique_beta_samples':v['unique_beta'],
        'alpha_stream_hash':v['alpha_stream_hash'],'beta_stream_hash':v['beta_stream_hash']}
        for s in stream_resources for fam,v in s['families'].items()]
    return {'schema_version':1,'support_rows':results,'proposal_stream_diversity':proposal_diversity,'within_seed_cross_method_overlap':pairwise,
        'cross_seed_same_method_reuse':reuse,'B1000_nearest_core_excitation_rank':ranks,
        'within_seed_overlap_summary_by_B':{str(b):summarize_jaccard([x for x in pairwise if x['B']==b]) for b in BUDGETS},
        'cross_seed_reuse_summary_by_B':{str(b):summarize_jaccard([x for x in reuse if x['B']==b]) for b in BUDGETS},
        'decoder_shortfalls':freeze['support_shortfall_count'],'oracle_access':False}

def resource_summary(science:Path,freeze:dict,rows:dict)->dict:
    core=json.loads((science/'core_manifest.json').read_text()); ft=json.loads((science/'feature_timing.json').read_text())
    stream_resources=[json.loads(p.read_text()) for p in (science/'proposal_resources').glob('*.json')]
    proposal_times=[x['proposal_wall_seconds'] for s in stream_resources for x in s['families'].values()]
    support_files=list((science/'decoded_supports').rglob('B*.json'))
    dec=[json.loads(p.read_text()) for p in support_files]
    streams={(s,f) for s in SEEDS for f in FAMILIES}
    assemblies=[]
    for s,f in streams:
        # Assembly metadata is repeated in each B row but represents one maximum-support build.
        row=rows[(s,f,1000)]; assemblies.append(row['H_CA_H_AA_cached_build_seconds'])
    solve_wall=sum(float(r['total_solve_wall_seconds']) for r in rows.values())
    solve_cpu=sum(float(r['total_solve_cpu_seconds']) for r in rows.values())
    csr_build_wall=sum(float(r['projected_to_csr_build_seconds']) for r in rows.values())
    eig_wall=sum(float(r['eigensolver_wall_seconds']) for r in rows.values())
    eig_cpu=sum(float(r['eigensolver_cpu_seconds']) for r in rows.values())
    assembly_wall=sum(float(x['H_CA_build_wall_seconds'])+float(x['H_AA_build_wall_seconds']) for x in assemblies)
    assembly_cpu=sum(float(x['H_CA_build_cpu_seconds'])+float(x['H_AA_build_cpu_seconds']) for x in assemblies)
    return {'schema_version':1,'core':{'ASCI_wall_seconds':core['asci_wall_seconds'],'H_CC_build_wall_seconds':core['H_CC_build_wall_seconds'],
        'H_CC_build_cpu_seconds':core['H_CC_build_cpu_seconds'],'core_eigensolver_wall_seconds':core['core_eigensolver_wall_seconds'],
        'core_eigensolver_cpu_seconds':core['core_eigensolver_cpu_seconds']},
        'features':ft,'proposal_generation':{'count':len(proposal_times),'wall_seconds_sum':sum(proposal_times),'max_stream_seconds':max(proposal_times)},
        'decoder':{'count':len(dec),'pairing_seconds_sum':sum(x['pairing_runtime_seconds'] for x in dec),
            'screening_seconds_sum':sum(x['screening_runtime_seconds'] for x in dec)},
        'maximum_augmentation_block_builds':len(assemblies),'H_CA_H_AA_wall_seconds_sum':assembly_wall,
        'H_CA_H_AA_cpu_seconds_sum':assembly_cpu,'eigensolves':len(rows),'solve_wall_seconds_sum':solve_wall,
        'solve_cpu_seconds_sum':solve_cpu,'projected_to_csr_build_wall_seconds_sum':csr_build_wall,
        'eigensolver_wall_seconds_sum':eig_wall,'eigensolver_cpu_seconds_sum':eig_cpu,
        'solver_peak_RSS_bytes':max(int(r['peak_rss_bytes']) for r in rows.values()),
        'peak_RSS_bytes':max(int(ft['peak_rss_bytes']),max(int(r['peak_rss_bytes']) for r in rows.values())),
        'peak_RSS_stage':'feature construction' if int(ft['peak_rss_bytes'])>=max(int(r['peak_rss_bytes']) for r in rows.values()) else 'projected solver',
        'total_observed_wall_component_sum_seconds':core['asci_wall_seconds']+core['H_CC_build_wall_seconds']+
           ft['external_residual_construction_seconds']+ft['occupation_pair_seconds']+ft['excitation_classification_seconds']+
           ft['feature_compression_seconds']+sum(proposal_times)+sum(x['pairing_runtime_seconds']+x['screening_runtime_seconds'] for x in dec)+assembly_wall+solve_wall,
        'post_augmentation_full_residuals':'omitted uniformly; core external-residual pass took %.3f s and scaling to 200 states is substantial'%ft['external_residual_construction_seconds'],
        'backend':'csr_numba','tolerance':1e-9}

def create_plots(science:Path,analysis:dict,resources:dict)->None:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    figdir=science/'figures'; figdir.mkdir(parents=True,exist_ok=True)
    colors={'primary':'#d95f02','replication':'#1b6ca8'}
    # A: G by method, seed markers plus panel means and sample SD.
    fig,ax=plt.subplots(figsize=(11,6.5)); x=np.arange(len(BUDGETS))
    markers={'primary':'o','replication':'^'}
    family_colors=dict(zip(FAMILIES,('#3b6fb6','#df7b27','#5a9a55','#a14fa3','#252525')))
    for fam in FAMILIES:
        for seed in SEEDS:
            panel='primary' if seed in PRIMARY else 'replication'; y=[analysis['rows'][(seed,fam,b)]['G_Eh']*1000 for b in BUDGETS]
            ax.plot(x,y,color=family_colors[fam],alpha=.18,lw=.8,marker=markers[panel],ms=2)
        for seeds,panel,ls in ((PRIMARY,'primary','-'),(REPLICATION,'replication','--')):
            vals=np.array([[analysis['rows'][(s,fam,b)]['G_Eh']*1000 for b in BUDGETS] for s in seeds])
            ax.errorbar(x,vals.mean(0),yerr=vals.std(0,ddof=1),color=family_colors[fam],marker=markers[panel],ls=ls,lw=1.6,capsize=3,label=f'{FAMILY_LABELS[fam]} · {panel}')
    ax.set(xticks=x,xticklabels=BUDGETS,xlabel='B (unique joint determinants)',ylabel='Variational gain G (mEh)',title='K=1000 RC-HSQD-v1 and matched controls')
    ax.grid(alpha=.2); ax.legend(ncol=2,fontsize=8); fig.tight_layout(); fig.savefig(figdir/'A_G_by_method.png',dpi=220); plt.close(fig)
    for key,title,filename in (('X_Q_Eh','Primary quantum-utility contrast X_Q','B_X_Q.png'),('X_coh_Eh','Coherence contrast X_coh','C_X_coh.png')):
        fig,ax=plt.subplots(figsize=(9,5.5));
        for seed in SEEDS:
            panel='primary' if seed in PRIMARY else 'replication'; vals=[analysis['rows'][(seed,RC,b)]['G_Eh']-max(analysis['rows'][(seed,FEATURE,b)]['G_Eh'],analysis['rows'][(seed,DEPHASED,b)]['G_Eh']) if key=='X_Q_Eh' else analysis['rows'][(seed,RC,b)]['G_Eh']-analysis['rows'][(seed,DEPHASED,b)]['G_Eh'] for b in BUDGETS]
            ax.plot(x,np.asarray(vals)*1000,color=colors[panel],marker=markers[panel],alpha=.65,lw=.8,label=None)
        for seeds,panel,ls,label in ((PRIMARY,'primary','-','Primary mean'),(REPLICATION,'replication','--','Replication mean'),(SEEDS,'#333333',':','Combined descriptive mean')):
            vals=[]
            for s in seeds:
                vals.append([analysis['rows'][(s,RC,b)]['G_Eh']-max(analysis['rows'][(s,FEATURE,b)]['G_Eh'],analysis['rows'][(s,DEPHASED,b)]['G_Eh']) if key=='X_Q_Eh' else analysis['rows'][(s,RC,b)]['G_Eh']-analysis['rows'][(s,DEPHASED,b)]['G_Eh'] for b in BUDGETS])
            ax.plot(x,np.mean(vals,axis=0)*1000,color=colors.get(panel,panel),marker='s',ls=ls,lw=2.2,label=label)
        ax.axhline(0,color='black',lw=1); ax.set(xticks=x,xticklabels=BUDGETS,xlabel='B',ylabel='Paired contrast (mEh)',title=title); ax.grid(alpha=.2); ax.legend(); fig.tight_layout(); fig.savefig(figdir/filename,dpi=220); plt.close(fig)
    # D: paired coherent/dephased values, one line per seed.
    fig,axs=plt.subplots(1,4,figsize=(13,4),sharey=True)
    for ax,b in zip(axs,BUDGETS):
        for seed in SEEDS:
            panel='primary' if seed in PRIMARY else 'replication'; ax.plot([0,1],[analysis['rows'][(seed,DEPHASED,b)]['G_Eh']*1000,analysis['rows'][(seed,RC,b)]['G_Eh']*1000],color=colors[panel],marker='o',alpha=.65,lw=.9)
        ax.set_xticks([0,1],['Dephased','RC']); ax.set_title(f'B={b}'); ax.grid(axis='y',alpha=.2)
    axs[0].set_ylabel('Variational gain (mEh)'); fig.suptitle('Paired dephased vs coherent RC-HSQD gains'); fig.tight_layout(); fig.savefig(figdir/'D_paired_coherence.png',dpi=220); plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5)); stage=['features','proposals','decoder','H_CA+H_AA','200 solves']; vals=[sum(resources['features'].get(k,0) for k in ('external_residual_construction_seconds','occupation_pair_seconds','excitation_classification_seconds','feature_compression_seconds')),resources['proposal_generation']['wall_seconds_sum'],resources['decoder']['pairing_seconds_sum']+resources['decoder']['screening_seconds_sum'],resources['H_CA_H_AA_wall_seconds_sum'],resources['solve_wall_seconds_sum']]
    ax.bar(stage,vals,color=['#777','#666','#555','#396','#28a']); ax.set_ylabel('Wall time (s)'); ax.set_title('Observed resource profile'); ax.tick_params(axis='x',rotation=20); ax.grid(axis='y',alpha=.2); fig.tight_layout(); fig.savefig(figdir/'E_resource_profile.png',dpi=220); plt.close(fig)

def write_analysis(science:Path)->dict:
    analysis=build_summaries(science); freeze=analysis['freeze']; rows=analysis['rows']
    for name,key in (('primary_results.json','primary'),('replication_results.json','replication'),('combined_results.json','combined')):
        payload=analysis[key]; payload['core_hash']=CORE_HASH; payload['feature_hash']=freeze['feature_hash']; payload['proposal_freeze_hash']=freeze['proposal_freeze_hash']; payload['method_labels']=FAMILY_LABELS
        (science/name).write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n')
    (science/'paired_contrasts.json').write_text(json.dumps(analysis['paired'],indent=2,sort_keys=True)+'\n')
    diag=support_diagnostics(science,freeze); (science/'method_overlap.json').write_text(json.dumps(diag,indent=2,sort_keys=True)+'\n')
    resources=resource_summary(science,freeze,rows); (science/'resource_summary.json').write_text(json.dumps(resources,indent=2,sort_keys=True)+'\n')
    create_plots(science,analysis,resources)
    return {'analysis':analysis,'resources':resources,'diagnostics':diag}
