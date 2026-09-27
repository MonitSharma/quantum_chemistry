import json
from pathlib import Path
import pytest

from chemistry.budget_sqd.k1000_science_analysis import _stats,load_validated_rows,_panel
from chemistry.budget_sqd.k1000_science_runner import (BUDGETS,FAMILIES,PRIMARY,REPLICATION,SEEDS,
    CORE_HASH,HAMILTONIAN_HASH,digest)

def _fake_science(root):
    root.mkdir(parents=True)
    core={'core_hash':CORE_HASH,'hamiltonian_sha256':HAMILTONIAN_HASH}
    (root/'core_manifest.json').write_text(json.dumps(core))
    rows=[]
    for seed in SEEDS:
        for method in FAMILIES:
            for b in BUDGETS:
                rows.append({'seed':seed,'proposer':method,'requested_B':b,'additions_hash':f'{seed}-{method}-{b}',
                    'ordered_additions_hash':f'ordered-{seed}-{method}-{b}'})
                row={'seed':seed,'proposer':method,'requested_B':b,'additions_hash':f'{seed}-{method}-{b}',
                    'ordered_additions_hash':f'ordered-{seed}-{method}-{b}','backend':'csr_numba','solver_tolerance':1e-9,
                    'converged':True,'residual_norm_Eh':1e-12,'core_hash':CORE_HASH,'feature_hash':'feature-hash',
                    'G_Eh':float(b)/100000}
                p=root/'rows'/str(seed)/method/f'B{b}.json'; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(row))
    freeze={'core_hash':CORE_HASH,'hamiltonian_sha256':HAMILTONIAN_HASH,'feature_hash':'feature-hash',
        'frozen_rows':rows,'augmented_energy_evaluations':0}
    freeze['proposal_freeze_hash']=digest(freeze)
    (root/'proposal_freeze.json').write_text(json.dumps(freeze))

def test_stats_are_paired_summary_friendly_and_include_sample_ci():
    x=_stats([1.,2.,3.])
    assert x['mean']==2 and x['sample_sd']==1 and x['median']==2
    assert x['ci95_mean_t'][0]<2<x['ci95_mean_t'][1]
    assert (x['positive'],x['zero_within_1e-12_Eh'],x['negative'])==(3,0,0)

def test_incomplete_or_numerically_failed_rows_are_rejected(tmp_path):
    sci=tmp_path/'science'; _fake_science(sci)
    freeze,rows=load_validated_rows(sci)
    assert len(rows)==200
    bad=sci/'rows'/str(PRIMARY[0])/FAMILIES[0]/'B100.json'; row=json.loads(bad.read_text()); row['residual_norm_Eh']=1.1e-9; bad.write_text(json.dumps(row))
    with pytest.raises(ValueError,match='rejected solver row'):
        load_validated_rows(sci)

def test_panel_computes_GC_and_contrasts_per_seed_before_aggregation(tmp_path):
    rows={}
    for seed in PRIMARY:
        for b in BUDGETS:
            vals={FAMILIES[0]:.01,FAMILIES[1]:.04,FAMILIES[2]:.02,
                  FAMILIES[3]:.03,FAMILIES[4]:.05}
            for fam,g in vals.items(): rows[(seed,fam,b)]={'G_Eh':g}
    p=_panel(tmp_path,rows,PRIMARY); first=p['budgets'][0]
    assert first['by_seed'][str(PRIMARY[0])]['G_C_Eh']==.04
    assert first['by_seed'][str(PRIMARY[0])]['X_Q_Eh']==pytest.approx(.01)
    assert first['by_seed'][str(PRIMARY[0])]['X_coh_Eh']==pytest.approx(.02)
