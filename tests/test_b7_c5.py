import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_c5_firewall_and_source_are_frozen_and_clean():
    firewall=json.loads((ROOT/'results/qat_phase_b7_2fe2s/c5/C5_ALLOWED_INFORMATION.json').read_text())
    assert firewall['control']=='C5_DICE_TRAINING_ATTRIBUTION'
    forbidden=' '.join(firewall['forbidden_information']).lower()
    assert 'sampled determinant stream' in forbidden and 'k10 energy' in forbidden
    source=(ROOT/'scripts/qat_phase_b7/build_c5_dice_training_attribution.py').read_text()
    assert 'dice_guided_training_path_high_angle_screen_v2.npz' not in source
    assert 'b6_reference' not in source
    manifest=json.loads((ROOT/'results/qat_phase_b7_2fe2s/c5/C5_DICE_TRAINING_ATTRIBUTION.json').read_text())
    assert manifest['anchor_size']==500 and manifest['randomness']=='none'
    assert manifest['source_k500_residual_norm'] < 1e-9
def test_c5_stopping_rule_boundary_cases_are_exact():
    rule=json.loads((ROOT/'results/qat_phase_b7_2fe2s/c5/B7_C5_STOPPING_RULE.json').read_text())
    assert rule['frozen_before_c5_k10'] is True
    assert [c['condition'] for c in rule['cases']]==['Delta5_mHa <= 0','0 < Delta5_mHa <= 10','Delta5_mHa > 10']
def test_c5_source_builder_refuses_forbidden_paths():
    source=(ROOT/'scripts/qat_phase_b7/build_c5_dice_training_attribution.py').read_text()
    assert 'local_sampling' not in source and 'b6_reference' not in source
def test_c5_is_the_only_new_server_control_and_stays_k10_only():
    launcher=(ROOT/'scripts/qat_phase_b7/run_server_controls.sh').read_text()
    gate=(ROOT/'scripts/qat_phase_b7/validate_b7_gate.py').read_text()
    assert 'C5_DICE_TRAINING_ATTRIBUTION' in launcher and 'C5_DICE_TRAINING_ATTRIBUTION' in gate
    assert '--target-size 10000' in launcher
    assert '--target-size 25000' not in launcher and '--target-size 50000' not in launcher
