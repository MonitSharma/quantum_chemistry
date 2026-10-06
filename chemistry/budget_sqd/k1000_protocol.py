"""Frozen K=1000 RC-HSQD execution panels and complete-matrix summaries."""
from __future__ import annotations
import statistics
from collections import defaultdict
PRIMARY_SEEDS=(20261001,20261002,20261003)
REPLICATION_SEEDS=(20261004,20261005,20261006,20261007,20261008,20261009,20261010)
ALL_SEEDS=PRIMARY_SEEDS+REPLICATION_SEEDS
BUDGETS=(100,250,500,1000)
PROPOSERS=('sector_random','feature_spin_swap','feature_blind','dephased_givens','coherent_rc_hsqd')

def validate_complete_matrix(rows, seeds=ALL_SEEDS):
    expected={(s,p,b) for s in seeds for p in PROPOSERS for b in BUDGETS}
    seen=set()
    for r in rows:
        key=(int(r['seed']),r['proposer'],int(r['B']))
        if key not in expected: raise ValueError(f'unexpected execution row: {key}')
        if key in seen: raise ValueError(f'duplicate execution row: {key}')
        if r.get('G_Eh') is None or r.get('E_aug_Eh') is None: raise ValueError(f'incomplete solver result: {key}')
        seen.add(key)
    missing=expected-seen
    if missing: raise ValueError(f'execution matrix is missing {len(missing)} rows: {sorted(missing)[:5]}')
    return True

def seed_contrasts(rows, seeds=ALL_SEEDS):
    index={(int(r['seed']),r['proposer'],int(r['B'])):r for r in rows}
    out=[]
    for seed in seeds:
        for B in BUDGETS:
            rc=index[(seed,'coherent_rc_hsqd',B)]['G_Eh']
            deph=index[(seed,'dephased_givens',B)]['G_Eh']
            feat=index[(seed,'feature_spin_swap',B)]['G_Eh']
            gc=max(deph,feat)
            out.append({'seed':seed,'panel':'primary' if seed in PRIMARY_SEEDS else 'replication','B':B,
                'G_RC':rc,'G_feature_spin_swap':feat,'G_dephased':deph,'G_C':gc,'X_coh':rc-deph,'X_Q':rc-gc})
    return out

def summarize_panel(contrasts, seeds):
    selected=[r for r in contrasts if r['seed'] in seeds]
    out=[]
    for B in BUDGETS:
        rs=[r for r in selected if r['B']==B]
        item={'B':B,'n_seeds':len(rs),'seed_values':{m:[r[m] for r in rs] for m in ('X_Q','X_coh')}}
        for metric in ('G_RC','G_C','X_Q','X_coh'):
            vals=[float(r[metric]) for r in rs]
            item[metric]={'mean':statistics.mean(vals),'sample_sd':statistics.stdev(vals) if len(vals)>1 else 0.,
                'median':statistics.median(vals),'min':min(vals),'max':max(vals),
                'positive':sum(x>0 for x in vals),'zero':sum(x==0 for x in vals),'negative':sum(x<0 for x in vals)}
        out.append(item)
    return out
