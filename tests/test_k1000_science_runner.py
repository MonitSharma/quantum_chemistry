import inspect,hashlib
import pytest

from chemistry.budget_sqd.determinants import Determinant,hash_determinant_set
from chemistry.budget_sqd.k1000_science_runner import (
    BUDGETS,CORE_HASH,HAMILTONIAN_HASH,FAMILIES,PRIMARY,REPLICATION,SEEDS,
    validate_nested_supports,validate_proposal_freeze,
)

def test_frozen_science_constants_and_panel_partition():
    assert CORE_HASH=='b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81'
    assert HAMILTONIAN_HASH=='60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba'
    assert PRIMARY==(20261001,20261002,20261003)
    assert REPLICATION==(20261004,20261005,20261006,20261007,20261008,20261009,20261010)
    assert tuple(sorted(PRIMARY+REPLICATION))==SEEDS
    assert BUDGETS==(100,250,500,1000)
    assert len(FAMILIES)==5
    from pathlib import Path
    h=Path('results/fe2s2_classical/fe2s2_40q_rhf_basis.npz').read_bytes()
    assert hashlib.sha256(h).hexdigest()==HAMILTONIAN_HASH

def test_proposal_freeze_requires_all_rows_and_no_energy_outcomes():
    rows=[{'seed':s,'proposer':f,'requested_B':b} for s in SEEDS for f in FAMILIES for b in BUDGETS]
    from chemistry.budget_sqd.k1000_science_runner import digest
    freeze={'frozen_rows':rows,'augmented_energy_evaluations':0}
    freeze['proposal_freeze_hash']=digest(freeze)
    validate_proposal_freeze(freeze)
    bad=dict(freeze); bad['frozen_rows']=rows[:-1]
    with pytest.raises(ValueError,match='200 frozen'):
        validate_proposal_freeze(bad)
    bad=dict(freeze); bad['frozen_rows']=[*rows[:-1],{**rows[-1],'E_aug_Eh':-116.0}]
    bad['proposal_freeze_hash']=digest({k:v for k,v in bad.items() if k!='proposal_freeze_hash'})
    with pytest.raises(ValueError,match='energy outcomes'):
        validate_proposal_freeze(bad)

def test_nested_supports_are_exact_prefixes_even_with_shortfalls():
    a,b,c=Determinant(3,3),Determinant(5,3),Determinant(9,3)
    validate_nested_supports({100:(a,),250:(a,b),500:(a,b,c),1000:(a,b,c)})
    with pytest.raises(ValueError,match='exact prefix'):
        validate_nested_supports({100:(a,),250:(b,),500:(a,b,c),1000:(a,b,c)})

def test_science_runner_has_no_oracle_or_provider_entrypoints():
    from chemistry.budget_sqd import k1000_science_runner as runner
    source=inspect.getsource(runner)
    assert 'full_cas' not in source.lower()
    assert 'tracker #239' not in source.lower()
    assert 'from qiskit' not in source.lower()
    assert 'backend.run(' not in source.lower()
    assert 'backend=\'csr_numba\'' in source
    assert 'tolerance=TOL' in source
