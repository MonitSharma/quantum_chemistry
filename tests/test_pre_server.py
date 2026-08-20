from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.pre_server import (
    CorrelatedCandidateSpec, compress_generators, lucj_three_rotation_audit,
    matched_seed_manifest, novelty_metrics,
)


def _spec():
    return CorrelatedCandidateSpec("G128", "2fe_2s_30e_20o", "canonical", (31, 31), "dice_givens",
        tuple((i, i + 1) for i in range(4)), tuple((i % 2, (i + 1) % 2) for i in range(4)), (0, 1, 2, 3),
        (0.1, 0.2, 0.3, 0.4), (0, 0, 1, 1), "transition_mass", "abc", 7, "train=0..3;heldout=4")


def test_candidate_serialization_and_compression_are_deterministic():
    spec = _spec()
    assert spec.manifest()["candidate_hash"] == spec.manifest()["candidate_hash"]
    out = compress_generators(spec, [2, 3], [0.2, 0.9, 0.9, 0.1])
    assert [len(x.generator_orbitals) for x in out] == [2, 3]
    assert out[0].generator_orbitals == ((1, 2), (2, 3))


def test_novelty_and_matched_manifest():
    hf = get_hf_determinant(2, 2)
    a = Determinant.from_occ_list([0, 2], [0, 1])
    b = Determinant.from_occ_list([0, 2], [0, 3])
    metrics = novelty_metrics([hf, a, b], [hf, a], hf=hf)
    assert metrics["unique_support"] == 3 and metrics["novel_support"] == 1
    manifest = matched_seed_manifest({"z": [b], "a": [hf, a]}, anchor_count=1, method="EN_TOP_B", coefficient_core=2, batch_size=2, target_size=5)
    assert [row["arm"] for row in manifest["arms"]] == ["a", "z"]
    assert manifest["provider_calls"] == manifest["emulator_hqc"] == manifest["physical_hqc"] == 0


def test_lucj_three_rotation_audit_is_fail_closed():
    assert lucj_three_rotation_audit()["status"] == "LUCJ_IMPLEMENTATION_UNRESOLVED"
