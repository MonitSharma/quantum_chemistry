"""Unit tests for fe2s2_swarm safety invariants and Helios-2E QIR helpers."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.fe2s2_swarm.helios2e_runner import (
    ALLOWED_SYSTEMS,
    assert_safe_helios_config,
    parse_qir_labeled_results,
)


class _DummyCfg:
    def __init__(self, name: str, hardware: bool = False):
        self.system_name = name
        self._hw = hardware

    def targets_hardware_device(self) -> bool:
        return self._hw


def test_helios_safety_blocks_real_qpus():
    assert ALLOWED_SYSTEMS == frozenset({"Helios-2SC", "Helios-2E"})
    assert_safe_helios_config(_DummyCfg("Helios-2SC", hardware=False))
    assert_safe_helios_config(_DummyCfg("Helios-2E", hardware=False))

    for forbidden in ("Helios-1", "Helios-2", "H2-1", "H2-2", "Helios-1E"):
        try:
            assert_safe_helios_config(_DummyCfg(forbidden, hardware=False))
            raise AssertionError(f"Expected {forbidden} to be blocked")
        except RuntimeError as exc:
            assert "BLOCKED" in str(exc)

    try:
        assert_safe_helios_config(_DummyCfg("Helios-2E", hardware=True))
        raise AssertionError("Expected hardware=True to be blocked")
    except RuntimeError as exc:
        assert "BLOCKED" in str(exc)


def test_parse_qir_labeled_results():
    sample = (
        "HEADER\tschema_id\tlabeled\n"
        "HEADER\tschema_version\t2.1\n"
        "START\n"
        "METADATA\tentry_point\n"
        "OUTPUT\tINT\t1\tc[2]\n"
        "OUTPUT\tINT\t0\tc[0]\n"
        "OUTPUT\tINT\t1\tc[3]\n"
        "OUTPUT\tINT\t0\tc[1]\n"
        "END\t0\n"
        "START\n"
        "OUTPUT\tINT\t1\tc[0]\n"
        "OUTPUT\tINT\t1\tc[1]\n"
        "OUTPUT\tINT\t0\tc[2]\n"
        "OUTPUT\tINT\t0\tc[3]\n"
        "END\t0\n"
    )
    arr = parse_qir_labeled_results(sample, 4)
    expected = np.array([[0, 0, 1, 1], [1, 1, 0, 0]], dtype=np.uint8)
    assert np.array_equal(arr, expected)


def test_parse_40q_qir_results():
    lines = ["HEADER\tschema_id\tlabeled", "HEADER\tschema_version\t2.1", "START"]
    for i in range(40):
        val = 1 if (i < 15 or (20 <= i < 35)) else 0
        lines.append(f"OUTPUT\tINT\t{val}\tc[{i}]")
    lines.append("END\t0")
    arr = parse_qir_labeled_results("\n".join(lines), 40)
    assert arr.shape == (1, 40)
    assert int(arr[0, :20].sum()) == 15
    assert int(arr[0, 20:].sum()) == 15


def test_parse_glued_and_chunked_qir_results():
    # Simulate Helios-2E 2-chunk 4-shot output: chunk 0 has 2 shots, chunk 1 has 1 replay dup + 2 new shots
    chunk0 = (
        "HEADER\tschema_id\tlabeled\n"
        "START\nOUTPUT\tINT\t1\tc[0]\nOUTPUT\tINT\t0\tc[1]\nEND\t0\n"
        "START\nOUTPUT\tINT\t0\tc[0]\nOUTPUT\tINT\t1\tc[1]\nEND\t0\n"
    )
    chunk1 = (
        "HEADER\tschema_id\tlabeled\n"
        "START\n"
        "OUTPUT\tINT\t1\tc[0]\nOUTPUT\tINT\t0\tc[1]\n"  # replay duplicate of chunk0[0]
        "OUTPUT\tINT\t1\tc[0]\nOUTPUT\tINT\t1\tc[1]\n"  # real shot 3 (no START/END!)
        "OUTPUT\tINT\t0\tc[0]\nOUTPUT\tINT\t0\tc[1]END\t0\n"  # real shot 4
    )
    arr = parse_qir_labeled_results(chunk0 + chunk1, 2)
    expected = np.array([[1, 0], [0, 1], [1, 1], [0, 0]], dtype=np.uint8)
    assert np.array_equal(arr, expected)


if __name__ == "__main__":
    test_helios_safety_blocks_real_qpus()
    test_parse_qir_labeled_results()
    test_parse_40q_qir_results()
    test_parse_glued_and_chunked_qir_results()
    print("ALL_SAFETY_TESTS_PASS")
