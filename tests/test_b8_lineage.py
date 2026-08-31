import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_b8_inventory_is_complete_and_zero_resource():
    payload=json.loads((ROOT/'results/qat_phase_b8_2fe2s/B8_DATA_INVENTORY.json').read_text())
    assert payload['status']=='B8_DATA_INVENTORY_FROZEN'
    assert not [x for x in payload['artifacts'] if not x['exists']]
    assert payload['coefficient_vectors_stored'] is False
    assert payload['provider_calls']==payload['emulator_hqc']==payload['physical_hqc']==0
def test_b8_lineage_uses_exact_project_connectivity_and_no_quantum_path():
    source=(ROOT/'scripts/qat_phase_b8/analyze_lineage.py').read_text()
    assert 'iter_connected_excitations' in source
    assert 'joint_matrix_element' in source
    assert 'provider_calls' in source and 'emulator_hqc' in source and 'physical_hqc' in source
    assert 'quantinuum' not in source.lower() and 'qpu' not in source.lower()
def test_b8_final_space_inputs_are_frozen_and_unique():
    for path in ('results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json','results/qat_phase_b7_2fe2s/b6_reference/k25/s1_g128_k25000_determinants.json','results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0_determinants.json','results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json'):
        data=json.loads((ROOT/path).read_text())
        pairs=[(int(x['alpha']),int(x['beta'])) for x in data['determinants']]
        assert len(pairs)==len(set(pairs))==data['determinant_count']
