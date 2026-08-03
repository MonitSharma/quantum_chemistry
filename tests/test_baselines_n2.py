import pytest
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
def n2_system():
    npz_path = "/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/n2_16q.npz"
    EXPECTED_HASH = "c69163f118534117291b20edb8330348bd44a6b6a95b71ce43e90b03e678adfc"
    
    if not Path(npz_path).is_file():
        pytest.skip("external N2 canonical NPZ is not present in this checkout")
    system = CanonicalSystem.load(npz_path)
    system.verify_hashes(EXPECTED_HASH)
    system.verify_particle_numbers((4, 4))
    assert system.norb == 8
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
def test_n2_canonical_generators(n2_system, generator_func, kwargs):
    """
    Ensures that every generator respects exact K dimensional sub-spaces.
    """
    norb = n2_system.norb
    nelec = n2_system.nelec
    k_max = 20
    
    # Inject Hamiltonians if required by generator
    if generator_func not in [generate_uniform_proposals]:
        kwargs["h1e"] = n2_system.h1e
        kwargs["eri"] = n2_system.eri
        kwargs["ecore"] = n2_system.ecore
        
    prop_set = generator_func(norb=norb, nelec=nelec, k_max=k_max, **kwargs)
    
    if not prop_set.converged and prop_set.warnings and ("BackendUnavailable" in prop_set.warnings[0] or "CCSD did not converge" in prop_set.warnings[0]):
        pytest.skip(f"Skipping due to intentional failure mode: {prop_set.warnings[0]}")
        
    assert prop_set.returned_k == k_max, f"Expected {k_max}, got {prop_set.returned_k}"
    assert len(prop_set.items) == k_max
    assert prop_set.reference_included, "Reference (HF) state was not included!"
    
    # Ensure deduplication
    unique_dets = set(item.determinant for item in prop_set.items)
    assert len(unique_dets) == k_max, "Duplicate determinants found in proposal set"
