import numpy as np
import pytest
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.build_circuit_pool import build_circuit_pool
from chemistry.budget_sqd.compile_helios_metrics import preflight
from chemistry.budget_sqd.augmentation_benchmark import augment

def test_conventions_and_hash_are_stable():
    d=Determinant.from_occ_list([0,3],[1,2]); assert Determinant.from_bool_array(d.to_bool_array(5))==d; assert Determinant.from_sqd_convention(d.to_sqd_convention(5))==d
    assert hash_determinant_set([d])==hash_determinant_set([d]); assert d.excitation_rank(d)==0

def test_exact_joint_rejects_duplicates_and_monotonicity():
    h=np.diag([-1.,-.5,.5,1.]); eri=np.zeros((4,4,4,4)); d0=get_hf_determinant(2,2); d1=Determinant.from_occ_list([0,2],[0,1])
    with pytest.raises(ValueError): solve_exact_joint_subspace([d0,d0],h,eri,0.,(2,2))
    e0=solve_exact_joint_subspace([d0],h,eri,0.,(2,2)).variational_energy; e1=solve_exact_joint_subspace([d0,d1],h,eri,0.,(2,2)).variational_energy; assert e1<=e0+1e-10

def test_pool_and_preflight():
    pool=build_circuit_pool(); assert len(pool)==8 and all(len(c.graph_edges)==c.two_qubit_gates_before_compilation for c in pool)
    p=preflight(); assert p["submitted_jobs"]==0 and p["gate"]=="PASS"

def test_augmentation_exact_cardinality():
    a=[get_hf_determinant(2,2)]; c=[Determinant.from_occ_list([0,2],[0,1]),Determinant.from_occ_list([0,1],[0,2])]
    assert len(augment(a,c,2))==2
