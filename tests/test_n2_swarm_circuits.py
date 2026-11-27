"""Exact statevector unit tests for 56-qubit Spin-Adapted QRE and LUCJ baseline circuits."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
from pytket import Circuit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "n2_swarm"))

from n2_helios_runner import assert_emulator_only, decode_n2_bitstrings  # noqa: E402
from n2_vgsqd_circuits import (  # noqa: E402
    add_exact_double_excitation_4q,
    add_exact_single_excitation_2q,
    build_n2_lucj_1layer_baseline,
    build_n2_spin_adapted_qre_circuit,
    circuit_metadata,
)


def test_exact_double_excitation_4q_all_16_states():
    """Verify 4q double excitation acts ONLY on |1100> <-> |0011> and is identity on all other 14 states."""
    theta = 0.437
    circ = Circuit(4)
    add_exact_double_excitation_4q(circ, 0, 1, 2, 3, theta)
    U = circ.get_unitary()
    # pytket uses big-endian qubit ordering: bit 0 is MSB (q0 -> index 8, q1 -> 4, q2 -> 2, q3 -> 1)
    idx_1100 = 0b1100  # 12
    idx_0011 = 0b0011  # 3

    expected = np.eye(16, dtype=np.complex128)
    expected[idx_1100, idx_1100] = np.cos(theta)
    expected[idx_0011, idx_1100] = np.sin(theta)
    expected[idx_1100, idx_0011] = -np.sin(theta)
    expected[idx_0011, idx_0011] = np.cos(theta)

    # Check global phase invariance per entry (actually exact matrix match!)
    err = float(np.abs(U - expected).max())
    assert err < 1e-12, f"4q double excitation unitary mismatch: max err {err:.3e}"


def test_exact_single_excitation_2q_all_4_states():
    """Verify 2q single excitation acts ONLY on |10> <-> |01> and is identity on |00>, |11>."""
    theta = -0.312
    circ = Circuit(2)
    add_exact_single_excitation_2q(circ, 0, 1, theta)
    U = circ.get_unitary()
    expected = np.eye(4, dtype=np.complex128)
    # big-endian: |10> = 2, |01> = 1
    expected[2, 2] = np.cos(theta)
    expected[1, 2] = np.sin(theta)
    expected[2, 1] = -np.sin(theta)
    expected[1, 1] = np.cos(theta)
    err = float(np.abs(U - expected).max())
    assert err < 1e-12, f"2q single excitation unitary mismatch: max err {err:.3e}"


def test_56q_qre_and_lucj_circuit_construction():
    """Verify 56-qubit N2 QRE and 1-layer LUCJ circuits build cleanly with valid metadata."""
    occ = [0, 1, 2, 15, 16, 22, 25]
    qre = build_n2_spin_adapted_qre_circuit(
        occ_orbs=occ,
        pair_doubles=[(2, 17, 0.25), (22, 8, 0.30), (25, 11, 0.30)],
        open_doubles=[(2, 22, 17, 8, 0.15)],
        singles=[(2, 3, 0.05)],
    )
    meta_qre = circuit_metadata(qre, "n2_qre_smoke", "spin_adapted_qre")
    assert meta_qre.n_qubits == 56
    assert meta_qre.n_2q_gates > 0

    lucj = build_n2_lucj_1layer_baseline(
        occ_orbs=occ,
        givens_pairs=[(2, 17, 0.2), (22, 8, 0.25), (25, 11, 0.25)],
        zz_pairs=[(2, 2, 0.1), (17, 17, 0.1), (22, 22, 0.1)],
    )
    meta_lucj = circuit_metadata(lucj, "n2_lucj_smoke", "lucj_1layer_baseline")
    assert meta_lucj.n_qubits == 56
    assert meta_lucj.n_2q_gates > 0


def test_zero_qpu_guard_and_bitstring_decoder():
    """Verify hard guard blocks all real QPUs and allows only Helios-2E/Helios-2SC."""
    assert_emulator_only("Helios-2E")
    assert_emulator_only("Helios-2SC")
    for forbidden in ("Helios-1", "Helios-2", "H2-1", "H2-2", "H1-1", "H2-1E"):
        try:
            assert_emulator_only(forbidden)
            raise AssertionError(f"Expected PermissionError for {forbidden}")
        except PermissionError:
            pass

    # Test bitstring decoder on 2 valid shots + 1 invalid particle-number shot
    shots = np.zeros((3, 56), dtype=np.int64)
    occ = [0, 1, 2, 15, 16, 22, 25]
    for p in occ:
        shots[0, p] = 1
        shots[0, 28 + p] = 1
        shots[1, p] = 1
        shots[1, 28 + p] = 1
    # Excite pair 2 -> 17 in shot 1
    shots[1, 2] = 0; shots[1, 17] = 1
    shots[1, 28 + 2] = 0; shots[1, 28 + 17] = 1
    # Invalid shot 2: only 6 alpha electrons
    for p in occ[:-1]:
        shots[2, p] = 1
        shots[2, 28 + p] = 1
    dec = decode_n2_bitstrings(shots, norb=28, n_alpha=7, n_beta=7)
    assert dec["total_shots"] == 3
    assert dec["valid_shots"] == 2
    assert dec["distinct_valid"] == 2
    assert int(dec["alpha"][0]).bit_count() == 7
    assert int(dec["beta"][1]).bit_count() == 7


if __name__ == "__main__":
    test_exact_double_excitation_4q_all_16_states()
    test_exact_single_excitation_2q_all_4_states()
    test_56q_qre_and_lucj_circuit_construction()
    test_zero_qpu_guard_and_bitstring_decoder()
    print("ALL 4 CIRCUIT & GUARD TESTS PASSED")
