"""Shared authorization, accounting, and provenance rules for phase two."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

AUTH_PATH = Path("docs/operations/approvals/ALLOW_FE2S2_HELIOS_1E_PHASE2.json")
PILOT_COMMIT = "08f136ca5a38e0a07897fbffcd6cd8270dcd64c0"
TARGET = "Helios-1E"
HARD_CAP_HQC = 2500.0
PER_JOB_HARD_CAP_HQC = 150.0
MIN_CONFIDENCE = 95.0


def load_authorization(path: Path = AUTH_PATH) -> dict:
    if not path.is_file():
        raise RuntimeError(f"phase-two authorization artifact is missing: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "target": TARGET,
        "physical_execution_allowed": False,
        "starting_reported_balance_hqc": 10458.31,
        "preferred_campaign_cap_hqc": 1500.0,
        "hard_campaign_cap_hqc": HARD_CAP_HQC,
        "per_job_hard_cap_hqc": PER_JOB_HARD_CAP_HQC,
        "minimum_cost_confidence_percent": MIN_CONFIDENCE,
        "immutable_pilot_commit": PILOT_COMMIT,
        "branch": "codex/budget-sqd-2fe2s-final-validation",
    }
    for key, expected in required.items():
        if data.get(key) != expected:
            raise RuntimeError(f"phase-two authorization mismatch for {key}: {data.get(key)!r}")
    return data


def verify_pilot_ancestry(commit: str = PILOT_COMMIT) -> None:
    result = subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], check=False)
    if result.returncode != 0:
        raise RuntimeError("immutable pilot commit is not an ancestor of the current branch")


def validate_cost(predicted_hqc: float, confidence_percent: float, cumulative_hqc: float) -> None:
    if not (predicted_hqc >= 0.0 and predicted_hqc == predicted_hqc):
        raise RuntimeError("predicted HQC is unavailable or non-finite")
    if confidence_percent < MIN_CONFIDENCE:
        raise RuntimeError(f"cost confidence {confidence_percent} is below {MIN_CONFIDENCE}")
    if predicted_hqc > PER_JOB_HARD_CAP_HQC:
        raise RuntimeError(f"predicted per-job cost {predicted_hqc} exceeds {PER_JOB_HARD_CAP_HQC}")
    if cumulative_hqc + predicted_hqc > HARD_CAP_HQC:
        raise RuntimeError("projected phase-two spend exceeds 2500 HQC")


def job_identity(candidate_id: str, purpose: str, shots: int, independent_label: str) -> str:
    if not independent_label:
        raise ValueError("independent_label is required for every phase-two job")
    payload = {"candidate_id": candidate_id, "purpose": purpose, "shots": int(shots), "independent_label": independent_label}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()
