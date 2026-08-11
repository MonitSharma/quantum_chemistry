import json
from pathlib import Path

import numpy as np

from scripts.validation.forensic_h2_audit import (
    CAMPAIGN,
    expected_hf_pattern,
    hf_error_events,
    interpret_samples,
    measurement_map,
)


def test_hf_occupation_reconstruction_and_cbit_ordering():
    expected = expected_hf_pattern()
    assert expected.shape == (40,)
    assert expected[:20].tolist() == [1] * 15 + [0] * 5
    assert expected[20:].tolist() == [1] * 15 + [0] * 5
    rows = interpret_samples(np.asarray([expected], dtype=np.uint8), expected)
    assert rows[0]["hf_exact_count"] == 1
    assert rows[1]["hf_exact_count"] == 0


def test_alpha_beta_swap_is_not_allowed_by_frozen_mapping():
    expected = expected_hf_pattern()
    rows = interpret_samples(np.asarray([expected], dtype=np.uint8), expected)
    swapped = next(row for row in rows if row["interpretation"] == "alpha_beta_halves_swapped")
    assert swapped["consistent_with_frozen_mapping"] is False
    assert "symmetric" in swapped["interpretation_note"]


def test_measurement_map_reconstruction():
    mapping = measurement_map(expected_hf_pattern())
    assert len(mapping) == 40
    assert mapping[0]["classical_bit"] == "c0"
    assert mapping[0]["result_column"] == 0
    assert mapping[39]["classical_bit"] == "c39"
    assert mapping[39]["provider_bit_position_left_to_right"] == 0
    assert mapping[20]["spin_sector"] == "beta"
    assert mapping[20]["spatial_orbital"] == 0


def test_single_bit_error_identification_and_direction():
    expected = expected_hf_pattern()
    samples = np.asarray([expected, expected.copy()], dtype=np.uint8)
    samples[1, 16] = 1
    events, summary, morphology = hf_error_events(samples, expected, measurement_map(expected))
    assert len(events) == 1
    assert events[0]["classical_bit"] == "c16"
    assert events[0]["flip_direction"] == "0_to_1"
    assert summary[16]["n_errors"] == 1
    assert morphology["classification"] == "DISPERSED_SINGLE_BIT_ERRORS"


def test_reanalysis_is_deterministic_and_campaign_is_closed():
    reanalysis = json.loads((CAMPAIGN / "forensics_v1" / "reanalysis_reproducibility.json").read_text())
    state = json.loads((CAMPAIGN / "campaign_state.json").read_text())
    v1 = json.loads((CAMPAIGN / "protocol_v1_closeout.json").read_text())
    v2 = json.loads((CAMPAIGN / "v2_readiness.json").read_text())
    assert reanalysis["hf_reanalysis_matches"] is True
    assert reanalysis["smoke_reanalysis_matches"] is True
    assert reanalysis["differences"] == []
    assert state["submission_permitted"] is False
    assert v1["status"] == "CLOSED_CONSERVATIVELY"
    assert v2["submission_permitted"] is False
    assert v2["forensic_clearance"] is True
    assert v2["authorization_stage"] == "H2_V2_DISCOVERY_50_ONLY"
    assert v2["status"] == "DISCOVERY_50_SUBMITTED_PENDING_ANALYSIS"
