import ast
import json
from pathlib import Path
import pytest
from chemistry.budget_sqd.k1000_protocol import (
    ALL_SEEDS, PRIMARY_SEEDS, REPLICATION_SEEDS, BUDGETS, PROPOSERS,
    validate_complete_matrix, seed_contrasts, summarize_panel,
)

ROOT=Path(__file__).resolve().parents[1]

def test_frozen_seed_panels_match_execution_amendment():
    d=json.loads((ROOT/'research/2fe2s/hybrid/RESIDUAL_HSQD_K1000_EXECUTION_PREREGISTRATION.json').read_text())
    assert list(PRIMARY_SEEDS)==d['seeds']['primary_seeds']
    assert list(REPLICATION_SEEDS)==d['seeds']['replication_seeds']
    assert set(PRIMARY_SEEDS).isdisjoint(REPLICATION_SEEDS)
    assert len(ALL_SEEDS)==10

def test_full_execution_validator_rejects_missing_and_duplicate_rows():
    rows=[]
    for seed in ALL_SEEDS:
        for proposer in PROPOSERS:
            for B in BUDGETS:
                rows.append({'seed':seed,'proposer':proposer,'B':B,'G_Eh':0.,'E_aug_Eh':-1.})
    assert validate_complete_matrix(rows)
    with pytest.raises(ValueError,match='missing'):
        validate_complete_matrix(rows[:-1])
    with pytest.raises(ValueError,match='duplicate'):
        validate_complete_matrix(rows+[rows[0]])

def test_primary_replication_combined_summaries_keep_seed_panels_separate():
    rows=[]
    for seed in ALL_SEEDS:
        for B in BUDGETS:
            for p,val in [('coherent_rc_hsqd',.3),('feature_spin_swap',.1),('dephased_givens',.2)]:
                rows.append({'seed':seed,'proposer':p,'B':B,'G_Eh':val+seed*1e-9})
    c=seed_contrasts(rows)
    p=summarize_panel(c,PRIMARY_SEEDS); r=summarize_panel(c,REPLICATION_SEEDS); combined=summarize_panel(c,ALL_SEEDS)
    assert p[0]['n_seeds']==3 and r[0]['n_seeds']==7 and combined[0]['n_seeds']==10
    assert len(p[0]['X_Q']['positive'].__str__())>0
    assert len(p[0]['seed_values']['X_Q'])==3 and len(r[0]['seed_values']['X_Q'])==7
    assert all(x['X_Q']>0 for x in c)

def test_preflight_and_runner_are_offline_and_fail_closed():
    pre=(ROOT/'scripts/analysis/preflight_residual_hsqd_k1000.py').read_text()
    run=(ROOT/'scripts/analysis/run_residual_hsqd_k1000.py').read_text()
    assert 'execution_gate' in pre and "'HOLD'" in pre and "'PASS'" in pre
    assert "execution_gate')!='PASS'" in run
    for source in (pre,run):
        assert 'retained_full_cas' not in source.lower()
        assert 'Tracker #239' not in source
        assert 'requests.post' not in source and 'qiskit_ibm_runtime' not in source

def test_solver_selects_matrix_free_route_above_frozen_dense_threshold():
    src=(ROOT/'chemistry/budget_sqd/fixed_subspace_solver.py').read_text()
    assert 'dense_limit: int = 500' in src
    assert 'if K <= dense_limit:' in src and 'LinearOperator(' in src and 'eigsh(' in src
