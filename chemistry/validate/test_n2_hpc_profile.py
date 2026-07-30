"""Configuration test for the fresh N2 HPC forward profile."""

from dmrg import (
    _result_config_payload,
    _rss_promotion_stop_message,
    stable_hash,
)
from run_n2_curve import profile_settings


def test_hpc_profile_is_forward_only_and_reaches_m2000():
    profile = profile_settings("hpc_forward")
    assert profile.bond_dimensions == (250, 500, 1000, 1500, 2000)
    assert profile.reverse_bond_dimensions == ()
    assert profile.stack_memory_gb == 32.0


def test_unused_rss_gate_preserves_existing_checkpoint_hash():
    payload = _result_config_payload(
        fcidump_sha256=(
            "5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb"
        ),
        symm="SU2",
        point_group="c1",
        reorder="gaopt",
        bond_dims=(250, 500, 1000),
        reverse_bond_dims=(),
        seed=1234,
        n_threads=8,
        minimum_sweeps=6,
        maximum_sweeps=24,
        zero_noise_sweeps=4,
        energy_tolerance=1e-8,
        final_davidson_threshold=1e-9,
        early_davidson_threshold=1e-6,
        max_peak_rss_gib_before_next_stage=None,
    )
    assert stable_hash(payload) == (
        "de9834ee2df174a7b0c34a9a17ebafccefbc9dcb098591643462cdd1071607f6"
    )


def test_rss_gate_stops_at_limit_before_m2000():
    assert (
        _rss_promotion_stop_message(
            measured_peak_bytes=110 * (1024**3) - 1,
            limit_gib=110,
            next_bond_dimension=2000,
        )
        is None
    )
    message = _rss_promotion_stop_message(
        measured_peak_bytes=110 * (1024**3),
        limit_gib=110,
        next_bond_dimension=2000,
    )
    assert message is not None
    assert "M=2000" in message
    assert "110.000 GiB" in message
