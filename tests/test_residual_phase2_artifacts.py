"""Regression checks for completed offline residual-phase2 evidence."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    return json.loads((ROOT / relative).read_text())


def test_two_fe_orbopt_replay_and_strict_certificate():
    replay = load("results/residual_phase2/2fe_orbopt/primary/INDEPENDENT_REPLAY.json")
    strict = load("results/residual_phase2/2fe_orbopt/primary/STRICT_REDIAL_CERTIFICATE.json")
    assert replay["status"] == "PASS"
    assert strict["status"] == "PASS"
    assert replay["basis_size"] == 53158
    assert strict["strict_residual_norm"] < 1e-10
    assert strict["fcidump_sha256"] == (
        "e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414"
    )


def test_compact_core_is_deterministic_and_preserves_source_hash():
    core = load("results/residual_phase2/2fe_orbopt/primary/COMPACT_CORE.json")
    assert core["status"] == "PASS"
    assert core["source_basis_size"] == 53158
    assert core["fcidump_sha256"] == (
        "e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414"
    )
    rows = {int(row["k"]): row for row in core["cores"]}
    assert {50, 100, 250}.issubset(rows)
    for k in (50, 100, 250):
        assert len(rows[k]["determinants"]) == k
        assert rows[k]["coefficient_mass"] > 0


def test_offline_quantum_artifacts_have_zero_external_usage():
    paths = [
        "results/residual_phase2/coherent_krylov/4fe_k100_v3/COHERENT_KRYLOV.json",
        "results/residual_phase2/qsci_cmp/4fe_k100/QSCI_CMP.json",
    ]
    for path in paths:
        payload = load(path)
        assert payload["status"] == "PASS"
        assert payload["provider_calls"] == 0
        assert payload["emulator_hqc"] == 0
        assert payload["physical_hqc"] == 0


def test_coherence_and_first_order_gates_are_recorded():
    coherence = load("results/residual_phase2/coherence/4fe_k100/COHERENCE.json")
    first_order = load("results/residual_phase2/first_order/4fe_k100/FIRST_ORDER.json")
    assert coherence["status"] == "PASS"
    assert coherence["coherence_hypothesis"] == "COHERENCE_HYPOTHESIS_SUPPORTED"
    assert first_order["status"] == "PASS"
    assert first_order["coherence_promotion_gate"] == "COHERENT_RESIDUAL_SAMPLING_PROMISING"


def test_four_fe_scaling_completed_and_is_provider_free():
    scaling = load("results/residual_phase2/4fe_residual/FOUR_FE_SCALING.json")
    assert scaling["status"] == "PASS"
    assert scaling["source_basis_size"] == 10000
    assert scaling["fcidump_sha256"] == (
        "6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af"
    )
    assert scaling["wall_seconds"] > 40_000
    rows = {int(row["k"]): row for row in scaling["cores"]}
    assert {100, 250, 500, 1000} == set(rows)
    for row in rows.values():
        assert row["unique_external_candidates"] > row["k"]
        assert row["candidate_generation_cpu_hours"] >= 0
        assert len(row["budget_results"]) == 12


def test_two_fe_scaling_completed_and_hash_linked():
    scaling = load("results/residual_phase2/2fe_orbopt/primary/TWO_FE_SCALING.json")
    manifest = load(
        "results/residual_phase2/2fe_orbopt/primary/TWO_FE_SCALING_RUN_MANIFEST.json"
    )
    assert scaling["status"] == "PASS"
    assert scaling["fcidump_sha256"] == (
        "e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414"
    )
    assert manifest["completion_status"] == "PASS"
    assert manifest["output_sha256"] == (
        "b3d2535421ba269d3a2f105825ede75c0d69b248d94be11928b55e80f541c959"
    )
    assert {int(row["k"]) for row in scaling["cores"]} == {
        50,
        100,
        250,
        3834,
        7896,
        23954,
        44798,
    }
    assert all(len(row["budget_results"]) == 12 for row in scaling["cores"])
    best = min(
        (
            entry | {"core_k": row["k"]}
            for row in scaling["cores"]
            for entry in row["budget_results"]
        ),
        key=lambda entry: entry["energy_eh"],
    )
    assert best["energy_eh"] == -116.57910389491774
    assert best["method"] == "multireference_en_pt2"
    assert best["core_k"] == 44798


def test_two_fe_bounded_rerun_is_determinant_level_certified():
    root = "results/residual_phase2/2fe_orbopt/rerun_60404e2"
    scaling = load(f"{root}/TWO_FE_SCALING_RERUN_60404e2.json")
    audit = load(f"{root}/TWO_FE_SCALING_RERUN_60404e2_AUDIT.json")
    manifest = load(f"{root}/TWO_FE_SCALING_RERUN_60404e2_RUN_MANIFEST.json")
    assert scaling["status"] == "PASS"
    assert audit["status"] == "PASS"
    assert audit["count"] == 36
    assert manifest["completion_status"] == "PASS"
    assert {int(core["k"]) for core in scaling["cores"]} == {50, 100, 250}
    assert all(len(core["budget_results"]) == 12 for core in scaling["cores"])
    assert all(
        check["energy_match"]
        and check["basis_hash_match"]
        and check["file_hash_match"]
        and check["residual_pass"]
        for check in audit["checks"]
    )


def test_streaming_determinant_packing_is_reversible_and_sector_safe():
    from chemistry.budget_sqd.determinants import Determinant
    from scripts.residual_phase2.streaming_residual_engine import pack_determinant, unpack_determinant

    original = Determinant((1 << 0) | (1 << 7) | (1 << 19), (1 << 2) | (1 << 8))
    packed = pack_determinant(original, 20)
    assert unpack_determinant(packed, 20) == original
    assert pack_determinant(Determinant(original.alpha, original.beta), 20) == packed
