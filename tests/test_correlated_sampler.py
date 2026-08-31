import numpy as np
import pytest

from chemistry.budget_sqd.correlated_sampler import (
    CorrelatedSamplerSpec,
    build_qiskit_circuit,
    resource_metrics,
    sample_with_aer_mps,
    sample_with_cudaq_direct_tensornet,
    sector_counts,
    _rows_from_cudaq_counts,
)
from chemistry.budget_sqd.secondary_sampler import PairedDoubleSpec, fermionic_double_unitary, resource_metrics as paired_resource_metrics
from scripts.qat_phase_b5.run_structured_recovery_screen import sqd_samples_to_canonical


def _small_spec() -> CorrelatedSamplerSpec:
    g = ((0, 15), (20, 35))
    return CorrelatedSamplerSpec(
        candidate_id="test_g_j_g",
        g1_edges=g,
        g1_angles=(0.17, -0.11),
        jastrow_edges=((0, 20), (15, 35), (0, 1)),
        jastrow_angles=(0.23, -0.19, 0.07),
        g2_edges=g,
        g2_angles=(-0.09, 0.13),
        seed=7,
    )


def test_correlated_spec_has_explicit_cross_spin_terms():
    spec = _small_spec()
    assert spec.cross_spin_jastrow_count == 2
    assert spec.same_spin_jastrow_count == 1
    metrics = resource_metrics(spec)
    assert metrics["native_zzphase_interaction_proxy"] == 3
    assert metrics["cross_spin_jastrow_interactions"] == 2


def test_correlated_circuit_preserves_particle_sector_under_local_mps():
    rows = sample_with_aer_mps(_small_spec(), shots=32, seed=19)
    assert rows.shape == (32, 40)
    assert sector_counts(rows)["bits_per_shot"] == 40
    assert sector_counts(rows)["valid_particle_sector_shots"] == 32


def test_interleaved_local_layout_preserves_logical_measurement_order():
    rows = sample_with_aer_mps(_small_spec(), shots=16, seed=23, layout="interleaved_spin")
    assert rows.shape == (16, 40)
    assert sector_counts(rows)["valid_particle_sector_shots"] == 16


@pytest.mark.optional_backend
def test_cudaq_tensornet_direct_path_preserves_particle_sector():
    rows = sample_with_cudaq_direct_tensornet(_small_spec(), shots=2, seed=29)
    assert rows.shape == (2, 40)
    assert sector_counts(rows)["valid_particle_sector_shots"] == 2


def test_cudaq_count_conversion_uses_q0_first_order():
    bitstring = "1" * 15 + "0" * 5 + "1" * 15 + "0" * 5
    rows = _rows_from_cudaq_counts({bitstring: 1}, 1)
    assert rows.shape == (1, 40)
    # The q0-first CUDA-Q string represents the repository HF determinant.
    assert not rows[0, :5].any() and rows[0, 5:20].all()
    assert not rows[0, 20:25].any() and rows[0, 25:40].all()


def test_two_jastrow_layers_are_explicitly_counted():
    spec = CorrelatedSamplerSpec(
        candidate_id="two-layer",
        g1_edges=((0, 1),),
        g1_angles=(0.1,),
        jastrow_edges=((0, 20),),
        jastrow_angles=(0.2,),
        g2_edges=((0, 1),),
        g2_angles=(0.1,),
        seed=3,
        jastrow_layers=2,
    )
    metrics = resource_metrics(spec)
    assert metrics["jastrow_layers"] == 2
    assert metrics["cross_spin_jastrow_interactions"] == 2
    assert metrics["native_zzphase_interaction_proxy"] == 2


def test_canonical_lucj_ordering_is_explicit_and_inverts_first_rotation():
    spec = CorrelatedSamplerSpec(
        candidate_id="canonical-lucj",
        g1_edges=((0, 1),),
        g1_angles=(0.1,),
        jastrow_edges=((0, 20),),
        jastrow_angles=(0.2,),
        g2_edges=((0, 1),),
        g2_angles=(0.1,),
        seed=4,
        ordering="lucj_u_j_u_dagger",
    )
    assert spec.manifest()["ordering"] == "lucj_u_j_u_dagger"
    assert resource_metrics(spec)["ansatz_ordering"] == "lucj_u_j_u_dagger"
    from chemistry.budget_sqd.correlated_sampler import _ordered_givens
    first, final = _ordered_givens(spec)
    assert first == (-0.1,)
    assert final == (0.1,)


def test_structured_recovery_decoder_round_trips_asymmetric_determinant():
    from chemistry.budget_sqd.determinants import Determinant

    determinant = Determinant.from_occ_list([0, 3, 7], [1, 5, 9])
    sqd = determinant.to_sqd_convention(10)[None, :]
    canonical = sqd_samples_to_canonical(sqd)
    assert canonical.shape == (1, 20)
    assert Determinant.from_bool_array(canonical[0]) == determinant


def test_unmeasured_circuit_contains_givens_and_controlled_phases():
    ops = resource_metrics(_small_spec(), build_qiskit_circuit(_small_spec(), measure=False))["qiskit_operation_counts"]
    assert ops.get("xx_plus_yy", 0) == 4
    assert ops.get("cp", 0) == 3


def test_secondary_paired_double_is_unitary_and_number_preserving():
    unitary = fermionic_double_unitary(0.17)
    number = np.diag([state.bit_count() for state in range(16)])
    assert np.allclose(unitary.conj().T @ unitary, np.eye(16), atol=1e-12)
    assert np.allclose(unitary @ number, number @ unitary, atol=1e-12)
    spec = PairedDoubleSpec("pair", ((0, 1, 2, 3),), (0.17,), 4)
    assert paired_resource_metrics(spec)["native_decomposition_status"] == "NOT_MEASURED_DENSE_UNITARY_GATE"


@pytest.mark.optional_backend
def test_direct_cudaq_givens_convention_matches_qiskit_small_oracle():
    import cudaq
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import XXPlusYYGate
    from qiskit.quantum_info import Statevector

    theta = 0.17
    cudaq.set_target("qpp-cpu")
    kernel = cudaq.make_kernel()
    qubits = kernel.qalloc(2)
    kernel.x(qubits[0])
    kernel.exp_pauli(-theta / 2.0, qubits, "XX")
    kernel.exp_pauli(-theta / 2.0, qubits, "YY")
    direct = np.asarray(cudaq.get_state(kernel))

    reference = QuantumCircuit(2)
    reference.x(0)
    reference.append(XXPlusYYGate(2.0 * theta, 0.0), [0, 1])
    oracle = Statevector.from_instruction(reference).data
    assert np.allclose(direct, oracle, atol=1e-10)
