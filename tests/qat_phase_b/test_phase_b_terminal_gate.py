import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / "results" / "qat_phase_b_2fe2s"


def load(name):
    return json.loads((PHASE / name).read_text(encoding="utf-8"))


def test_phase_b_stops_at_hamiltonian_gate_without_hardware():
    state = load("phase_b_state.json")
    assert state["final_decision"] == "QAT_SCI_HAMILTONIAN_MISMATCH"
    assert state["new_hqc_spent"] == 0.0
    assert state["new_physical_jobs_submitted"] == 0
    assert state["new_helios_jobs_submitted"] == 0
    assert state["hardware_confirmation_justified"] is False


def test_hamiltonian_mismatch_is_explicit():
    equivalence = load("hamiltonian/hamiltonian_equivalence.json")
    numerical = load("hamiltonian/numerical_comparison.json")
    assert equivalence["status"] == "UNRESOLVED_MISMATCH"
    assert numerical["status"] == "MISMATCH"
    assert numerical["one_electron_integrals"]["max_abs_difference"] > 1e-10


def test_tracker_snapshot_is_not_used_as_local_hamiltonian_evidence():
    snapshot = load("tracker_snapshot.json")
    assert snapshot["hamiltonian_id"] == "2fe_2s_30e_20o"
    assert snapshot["best_current_quantum_hybrid"]["energy_Eh"] == -116.6046821
    assert snapshot["best_current_overall_tracker_variational"]["energy_Eh"] == -116.605425
    assert snapshot["strongest_overall_reference"]["energy_Eh"] is None
