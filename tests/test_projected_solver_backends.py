import numpy as np
import pytest
from chemistry.budget_sqd.determinants import Determinant,get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import connected_determinants,build_sparse_hamiltonian
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix,build_hamiltonian_block
from chemistry.budget_sqd.projected_solver_backends import (BACKENDS,solve_projected,FrozenCoreProjectedHamiltonian)
from chemistry.budget_sqd.projected_solver_backends import connected_excitation_counts

def fixture():
    norb=4; rng=np.random.default_rng(402)
    h=rng.normal(size=(norb,norb)); h=(h+h.T)/2
    eri=rng.normal(size=(norb,norb,norb,norb)); eri=(eri+eri.transpose(1,0,2,3)+eri.transpose(0,1,3,2)+eri.transpose(2,3,0,1))/4
    hf=get_hf_determinant(2,2); dets=(hf,*list(connected_determinants(hf,norb))[:18])
    return norb,h,eri,.17,(2,2),dets

def test_connected_sparse_and_numba_dense_matrices_agree():
    n,h,e,ec,ne,dets=fixture(); dense=build_hamiltonian_matrix(dets,n,h,e,ec,ne)
    csr,_=build_sparse_hamiltonian(dets,n,h,e,ec,ne)
    np.testing.assert_allclose(dense,dense.T,atol=1e-12,rtol=0)
    np.testing.assert_allclose(csr.toarray(),dense,atol=1e-12,rtol=0)

def test_rectangular_numba_block_matches_full_matrix_slice():
    n,h,e,ec,ne,dets=fixture(); split=9
    full=build_hamiltonian_matrix(dets,n,h,e,ec,ne)
    block=build_hamiltonian_block(dets[:split],dets[split:],n,h,e,ec,ne)
    np.testing.assert_allclose(block,full[:split,split:],atol=1e-12,rtol=0)

@pytest.mark.parametrize('backend',BACKENDS)
def test_backends_match_dense_eigenpair_and_residual(backend):
    n,h,e,ec,ne,dets=fixture()
    ref=solve_projected(dets,n,h,e,ec,ne,backend='dense_numba',tolerance=1e-9)
    result=solve_projected(dets,n,h,e,ec,ne,backend=backend,tolerance=1e-9)
    assert abs(result.energy-ref.energy)<=1e-10
    assert result.residual_norm<=1e-9
    assert abs(np.vdot(result.coefficients,ref.coefficients))>1-1e-8
    assert result.backend==backend

def test_cached_assembly_nested_slices_and_warm_start_match_direct():
    n,h,e,ec,ne,dets=fixture(); core=tuple(dets[:8]); adds=tuple(dets[8:14])
    cache=FrozenCoreProjectedHamiltonian.build(core,n,h,e,ec,ne,hamiltonian_hash='toy',backend='csr_numba')
    maxmat=cache.build_maximum_augmented(adds)
    direct=build_hamiltonian_matrix(core+adds,n,h,e,ec,ne)
    np.testing.assert_allclose(maxmat,direct,atol=1e-12,rtol=0)
    nested={2:adds[:2],4:adds[:4],6:adds}
    warm=cache.solve_nested(nested,tolerance=1e-9)
    previous=cache.core_energy
    for b,r in warm.items():
        direct_b=solve_projected(core+adds[:b],n,h,e,ec,ne,backend='dense_numba',tolerance=1e-9)
        cold=solve_projected(core+adds[:b],n,h,e,ec,ne,backend='csr_numba',tolerance=1e-9,dense_matrix=maxmat[:len(core)+b,:len(core)+b])
        assert abs(r.energy-direct_b.energy)<=1e-10
        assert abs(r.energy-cold.energy)<=1e-10
        assert r.residual_norm<=1e-9 and r.warm_start_used
        assert cold.residual_norm<=1e-9
        assert r.energy<=previous+1e-10
        previous=r.energy
    with pytest.raises(ValueError,match='exact prefixes'):
        cache.solve_nested({2:adds[:2],4:adds[1:5]})

def test_frozen_core_hash_is_deterministic_and_backend_has_no_oracle_argument():
    from chemistry.budget_sqd.determinants import hash_determinant_set
    import inspect
    n,h,e,ec,ne,dets=fixture()
    assert hash_determinant_set(dets)==hash_determinant_set(tuple(dets))
    assert 'oracle' not in inspect.signature(FrozenCoreProjectedHamiltonian.build).parameters
    assert 'full_cas' not in inspect.signature(solve_projected).parameters

def test_cas_30e_20o_connected_target_count():
    assert connected_excitation_counts(20,(15,15))=={
        'alpha_singles':75,'beta_singles':75,'alpha_doubles':1050,
        'beta_doubles':1050,'mixed_doubles':5625,'total':7875}

def test_fixed_solver_backend_selection_is_explicit_and_legacy_remains_default():
    from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
    n,h,e,ec,ne,dets=fixture()
    legacy=solve_exact_joint_subspace(dets,h,e,ec,ne,tolerance=1e-9)
    selected=solve_exact_joint_subspace(dets,h,e,ec,ne,tolerance=1e-9,backend='dense_numba')
    assert legacy.backend_name=='legacy_auto' and selected.backend_name=='dense_numba'
    assert abs(legacy.variational_energy-selected.variational_energy)<=1e-10
    with pytest.raises(ValueError,match='backend'):
        solve_exact_joint_subspace(dets,h,e,ec,ne,backend='approximate')
