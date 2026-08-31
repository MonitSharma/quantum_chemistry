"""Authorization and accounting gates for phase-three Helios-1E work."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

AUTH_PATH = Path("docs/operations/approvals/ALLOW_FE2S2_HELIOS_1E_PHASE3.json")
TARGET = "Helios-1E"
PHASE2_COMMIT = "0dcce8c50e12628e46bb0722332c7a32a03a5e6c"
HARD_CAP_HQC = 1250.0
PER_JOB_HARD_CAP_HQC = 100.0
MIN_CONFIDENCE = 95.0
PROTOCOL_SHA256 = "c5e790bc2683f260437eb7f5e2babd426896dfbc8f6eedf08210ad53a2e53ef7"


def load_authorization(path: Path = AUTH_PATH) -> dict:
    if not path.is_file():
        raise RuntimeError(f"phase-three authorization artifact is missing: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    expected = {"target": TARGET, "physical_execution_allowed": False, "purpose": "fixed-budget validation, ablations and controls",
                "preferred_additional_spend_hqc": 750.0, "hard_additional_spend_cap_hqc": HARD_CAP_HQC,
                "per_job_hard_cap_hqc": PER_JOB_HARD_CAP_HQC, "minimum_cost_confidence_percent": MIN_CONFIDENCE,
                "phase2_completion_commit": PHASE2_COMMIT, "fixed_budget_analysis_protocol_sha256": PROTOCOL_SHA256,
                "branch": "codex/budget-sqd-2fe2s-final-validation"}
    for key, value in expected.items():
        if data.get(key) != value:
            raise RuntimeError(f"phase-three authorization mismatch for {key}: {data.get(key)!r}")
    return data


def verify_ancestry() -> None:
    if subprocess.run(["git", "merge-base", "--is-ancestor", PHASE2_COMMIT, "HEAD"], check=False).returncode != 0:
        raise RuntimeError("phase-two completion commit is not an ancestor of the current branch")


def validate_cost(predicted_hqc: float, confidence_percent: float, cumulative_hqc: float) -> None:
    if predicted_hqc < 0 or not (predicted_hqc == predicted_hqc):
        raise RuntimeError("predicted phase-three HQC is unavailable or non-finite")
    if confidence_percent < MIN_CONFIDENCE:
        raise RuntimeError("phase-three cost confidence is below 95 percent")
    if predicted_hqc > PER_JOB_HARD_CAP_HQC:
        raise RuntimeError("predicted phase-three per-job cost exceeds 100 HQC")
    if cumulative_hqc + predicted_hqc > HARD_CAP_HQC:
        raise RuntimeError("projected phase-three spend exceeds 1250 HQC")


def identity(candidate_id: str, purpose: str, shots: int, independent_label: str, variant_id: str = "") -> str:
    if not independent_label:
        raise ValueError("independent label is required")
    payload = {"candidate_id": candidate_id, "purpose": purpose, "shots": int(shots), "independent_label": independent_label, "variant_id": variant_id}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
