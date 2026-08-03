import pytest
import os
from pathlib import Path
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_uniform_proposals,
    generate_hf_singles_doubles,
    generate_diagonal_connected_proposals,
    generate_ccsd_amplitude_proposals,
    generate_denominator_proxy_proposals,
    generate_asci_proposals
)

@pytest.fixture(scope="module")
def fe2s2_system():
    npz_path = os.path.join("results", "fe2s2_classical", "fe2s2_40q_rhf_basis.npz")
    EXPECTED_HASH = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
    
    system = CanonicalSystem.load(npz_path)
    system.verify_hashes(EXPECTED_HASH)
    system.verify_particle_numbers((15, 15))
    assert system.norb == 20
    return system

@pytest.mark.integration
@pytest.mark.parametrize("generator_func, kwargs", [
    (generate_uniform_proposals, {"seed": 42}),
    (generate_hf_singles_doubles, {"ranking": "random", "seed": 42}),
    (generate_hf_singles_doubles, {"ranking": "diagonal"}),
    (generate_hf_singles_doubles, {"ranking": "abs_hf_coupling"}),
    (generate_hf_singles_doubles, {"ranking": "mp2_proxy"}),
    (generate_diagonal_connected_proposals, {}),
    (generate_denominator_proxy_proposals, {}),
    (generate_asci_proposals, {"n_iterations": 1, "search_size": 200}),
    (generate_ccsd_amplitude_proposals, {})
])
def test_fe2s2_canonical_generators(fe2s2_system, generator_func, kwargs):
    """
    Ensures that every generator respects exact K dimensional sub-spaces.
    """
    norb = fe2s2_system.norb
    nelec = fe2s2_system.nelec
    k_max = 20
    
    # Inject Hamiltonians if required by generator
    if generator_func not in [generate_uniform_proposals]:
        kwargs["h1e"] = fe2s2_system.h1e
        kwargs["eri"] = fe2s2_system.eri
        kwargs["ecore"] = fe2s2_system.ecore
        
    prop_set = generator_func(norb=norb, nelec=nelec, k_max=k_max, **kwargs)
    
    if not prop_set.converged and prop_set.warnings and ("BackendUnavailable" in prop_set.warnings[0] or "CCSD did not converge" in prop_set.warnings[0]):
        pytest.skip(f"Skipping due to intentional failure mode: {prop_set.warnings[0]}")
        
    assert prop_set.returned_k == k_max, f"Expected {k_max}, got {prop_set.returned_k}"
    assert len(prop_set.items) == k_max
    assert prop_set.reference_included, "Reference (HF) state was not included!"
    
    # Ensure deduplication
    unique_dets = set(item.determinant for item in prop_set.items)
    assert len(unique_dets) == k_max, "Duplicate determinants found in proposal set"
