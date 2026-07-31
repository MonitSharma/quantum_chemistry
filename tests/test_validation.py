import numpy as np
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_uniform_proposals,
    generate_hf_singles_doubles,
    generate_diagonal_connected_proposals,
    generate_denominator_proxy_proposals,
    generate_asci_proposals,
)
from chemistry.budget_sqd.fixed_subspace_solver import solve_cartesian_sqd_subspace, solve_exact_joint_subspace

def test_determinant_encoding():
    norb = 10
    d = Determinant(alpha=0b101, beta=0b010)
    
    assert Determinant.from_bool_array(d.to_bool_array(norb)) == d
    assert Determinant.from_sqd_convention(d.to_sqd_convention(norb)) == d
    print("test_determinant_encoding: PASS")

def mock_system():
    norb = 4
    nelec = (2, 2)
    h1e = np.diag([-1.0, -0.5, 0.5, 1.0])
    eri = np.zeros((norb, norb, norb, norb))
    for i in range(norb):
        eri[i, i, i, i] = 0.5
    ecore = 0.0
    return norb, nelec, h1e, eri, ecore

def test_exact_joint_solver_dimension():
    norb, nelec, h1e, eri, ecore = mock_system()
    d1 = Determinant(alpha=0b0011, beta=0b0011) # HF
    d2 = Determinant(alpha=0b0101, beta=0b0011) # alpha excitation
    
    res = solve_exact_joint_subspace([d1, d2], h1e, eri, ecore, nelec, 1e-8)
    assert res.basis_size == 2
    print("test_exact_joint_solver_dimension: PASS")

def test_cartesian_solver_dimension():
    norb, nelec, h1e, eri, ecore = mock_system()
    d1 = Determinant(alpha=0b0011, beta=0b0011)
    d2 = Determinant(alpha=0b0101, beta=0b0101) # double
    
    det_matrix = np.array([d1.to_sqd_convention(norb), d2.to_sqd_convention(norb)])
    res = solve_cartesian_sqd_subspace(det_matrix, h1e, eri, ecore, nelec, spin_sq=0.0)
    
    assert res.unique_alpha_strings == 2
    assert res.unique_beta_strings == 2
    assert res.cartesian_dimension == 4
    print("test_cartesian_solver_dimension: PASS")

def test_variational_monotonicity():
    norb, nelec, h1e, eri, ecore = mock_system()
    prop_set = generate_hf_singles_doubles(norb, nelec, 50, h1e=h1e, eri=eri, ecore=ecore, ranking="diagonal")
    dets = [item.determinant for item in prop_set.items]
    
    energies = []
    for k in [1, 5, 10]:
        if k > len(dets):
            break
        res = solve_exact_joint_subspace(dets[:k], h1e, eri, ecore, nelec, 1e-8)
        energies.append(res.variational_energy)
        
    for i in range(len(energies) - 1):
        assert energies[i] >= energies[i+1] - 1e-10
    print("test_variational_monotonicity: PASS")

def test_generator_invariants():
    norb, nelec, h1e, eri, ecore = mock_system()
    
    prop_set = generate_denominator_proxy_proposals(norb, nelec, h1e, eri, ecore, 5)
    
    assert prop_set.returned_k <= 5
    items = prop_set.items
    
    assert len(items) == len(set([item.determinant for item in items]))
    
    hf = Determinant.from_occ_list([0, 1], [0, 1])
    assert items[0].determinant == hf
    
    for item in items:
        assert item.determinant.is_valid(nelec[0], nelec[1])
    print("test_generator_invariants: PASS")

if __name__ == "__main__":
    test_determinant_encoding()
    test_exact_joint_solver_dimension()
    test_cartesian_solver_dimension()
    test_variational_monotonicity()
    test_generator_invariants()
