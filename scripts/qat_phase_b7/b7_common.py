"""Shared immutable inputs and metrics for the B7 matched-control study."""
from __future__ import annotations

import hashlib
import json
import ntpath
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NELEC = (15, 15)
NORB = 20
TARGET_SIZE = 10_000
ANCHOR_SIZE = 500
BATCH_SIZE = 1_000
COEFFICIENT_CORE = 1_000
METHOD = "EN_TOP_B"
EXECUTABLE_CONTROLS = {"C1_G8_D32", "C2_RANK_SPIN_MATCHED_RANDOM", "C3_HAMILTONIAN_PERTURBATIVE", "C4_ASCI_CIPSI", "C5_DICE_TRAINING_ATTRIBUTION"}
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
G128_ARCHIVE = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz"
G8_D32_ARCHIVE = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
G8_D32_CANDIDATE = "canonical_g8_d32_s0.3"
B6_REFERENCE = ROOT / "results/qat_phase_b7_2fe2s/b6_reference/B6_REFERENCE.json"
B6_K10_MANIFEST = ROOT / "results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json"
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_G128_ARCHIVE_SHA256 = "dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7"
EXPECTED_G8_D32_ARCHIVE_SHA256 = "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8"


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def determinant_dict(det) -> dict[str, int]:
    return {"alpha": int(det.alpha), "beta": int(det.beta)}


def determinants_from_manifest(path: Path = B6_K10_MANIFEST):
    from chemistry.budget_sqd.determinants import Determinant

    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA256:
        raise ValueError("B6 manifest Hamiltonian hash mismatch")
    return [Determinant(int(item["alpha"]), int(item["beta"])) for item in payload["determinants"]]


def load_archive_ordering(path: Path, candidate: str):
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.fixed_budget import rank_quantum_samples

    with np.load(path, allow_pickle=False) as archive:
        if candidate not in archive.files:
            raise ValueError(f"candidate {candidate!r} is absent from {path}: {archive.files}")
        samples = np.asarray(archive[candidate], dtype=bool)
    if samples.ndim != 2 or samples.shape[1] != 2 * NORB:
        raise ValueError(f"expected {2 * NORB}-bit samples, got {samples.shape}")
    canonical = np.asarray([Determinant.from_sqd_convention(row).to_bool_array(NORB) for row in samples], dtype=bool)
    return rank_quantum_samples(canonical, nelec=NELEC)[0]


def validate_control_source(manifest_path: Path) -> dict:
    """Bind one manifest to its actual NPZ bytes and decoded first-500 order."""
    from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash

    manifest_path = manifest_path.resolve()
    try:
        manifest_rel = manifest_path.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError("control manifest is outside repository") from exc
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    control = payload.get("control")
    if control not in EXECUTABLE_CONTROLS:
        raise ValueError(f"control is not executable: {control}")
    archive_value = payload.get("archive")
    candidate = payload.get("archive_candidate")
    expected_archive_sha = payload.get("archive_sha256")
    expected_anchor_hash = payload.get("initial_anchor_hash")
    expected_source_hash = payload.get("source_proposal_hash")
    if not all((archive_value, candidate, expected_archive_sha, expected_anchor_hash, expected_source_hash)):
        raise ValueError("control manifest is missing archive binding fields")
    if not isinstance(archive_value, str) or "\\" in archive_value:
        raise ValueError("control archive path is not canonical POSIX")
    if ntpath.splitdrive(archive_value)[0] or Path(archive_value).is_absolute():
        raise ValueError("control archive path must be repository-relative")
    archive_path = Path(archive_value)
    archive_path = (ROOT / archive_path).resolve()
    try:
        archive_path.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError("control archive path is outside repository") from exc
    if not archive_path.exists():
        raise ValueError(f"control archive is missing: {archive_path}")
    actual_archive_sha = sha256_path(archive_path)
    if actual_archive_sha != expected_archive_sha:
        raise ValueError("control archive SHA256 does not match manifest")
    ordering = load_archive_ordering(archive_path, candidate)
    anchors = ordering[:ANCHOR_SIZE]
    if len(anchors) != ANCHOR_SIZE or len(set(anchors)) != ANCHOR_SIZE:
        raise ValueError("control archive has fewer than 500 unique valid anchors")
    actual_anchor_hash = ordered_determinant_hash(anchors)
    if actual_anchor_hash != expected_anchor_hash:
        raise ValueError("decoded control anchor hash does not match manifest")
    actual_source_hash = canonical_sha256([determinant_dict(det) for det in anchors])
    if actual_source_hash != expected_source_hash:
        raise ValueError("decoded control source/proposal hash does not match manifest")
    manifest_determinants = payload.get("determinants")
    if manifest_determinants is not None and manifest_determinants[:ANCHOR_SIZE] != [determinant_dict(det) for det in anchors]:
        raise ValueError("manifest determinant ordering does not match decoded archive ordering")
    return {
        "control": control,
        "control_manifest": manifest_rel.as_posix(),
        "control_manifest_sha256": sha256_path(manifest_path),
        "archive": archive_path.relative_to(ROOT).as_posix(),
        "archive_sha256": actual_archive_sha,
        "archive_candidate": candidate,
        "verified_initial_anchor_hash": actual_anchor_hash,
        "source_proposal_hash": actual_source_hash,
        "initial_proposal_cost": payload.get("initial_proposal_cost", payload.get("proposal_cost")),
        "overlap_against_c0_g128": payload.get("overlap_against_c0_g128"),
    }


def excitation_key(det, hf) -> tuple[int, int, int, int, int, int]:
    alpha_rank = (det.alpha ^ hf.alpha).bit_count() // 2
    beta_rank = (det.beta ^ hf.beta).bit_count() // 2
    return (
        alpha_rank + beta_rank,
        alpha_rank,
        beta_rank,
        int(alpha_rank > 0 and beta_rank > 0),
        det.alpha.bit_count(),
        det.beta.bit_count(),
    )


def rank_summary(determinants, hf) -> dict:
    keys = [excitation_key(det, hf) for det in determinants]
    counts = Counter(str(key[0]) if key[0] < 4 else "4" for key in keys)
    return {
        "rank_counts": {str(rank): int(counts.get(str(rank), 0)) for rank in range(5)},
        "rank_3_plus_count": int(sum(counts.get(str(rank), 0) for rank in (3, 4))),
        "mixed_spin_count": int(sum(key[3] for key in keys)),
        "determinant_count": len(determinants),
    }


def overlap_metrics(control_anchor, g128_anchor, hf) -> dict:
    control_set = set(control_anchor)
    g128_set = set(g128_anchor)
    intersection = control_set & g128_set
    union = control_set | g128_set
    by_rank = {}
    for rank in range(5):
        control_rank = {det for det in control_set if min(excitation_key(det, hf)[0], 4) == rank}
        g128_rank = {det for det in g128_set if min(excitation_key(det, hf)[0], 4) == rank}
        by_rank[str(rank)] = {"control": len(control_rank), "g128": len(g128_rank), "intersection": len(control_rank & g128_rank)}
    return {
        "anchor_intersection_count": len(intersection),
        "anchor_jaccard": len(intersection) / len(union) if union else 1.0,
        "g128_only_anchors": len(g128_set - control_set),
        "control_only_anchors": len(control_set - g128_set),
        "overlap_by_rank": by_rank,
        "overlap_by_mixed_spin": {
            "mixed": {
                "control": sum(det.alpha != hf.alpha and det.beta != hf.beta for det in control_set),
                "g128": sum(det.alpha != hf.alpha and det.beta != hf.beta for det in g128_set),
                "intersection": sum(det in intersection and det.alpha != hf.alpha and det.beta != hf.beta for det in intersection),
            },
            "non_mixed": {
                "control": sum(not (det.alpha != hf.alpha and det.beta != hf.beta) for det in control_set),
                "g128": sum(not (det.alpha != hf.alpha and det.beta != hf.beta) for det in g128_set),
                "intersection": sum(det in intersection and not (det.alpha != hf.alpha and det.beta != hf.beta) for det in intersection),
            },
        },
    }
