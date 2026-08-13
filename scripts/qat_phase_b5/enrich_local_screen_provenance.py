"""Attach reproducibility metadata to completed zero-HQC local screens."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = tuple(
    path for path in sorted((ROOT / "results/qat_phase_b5_2fe2s/local_sampling").glob("correlated_sampler_*.json"))
    if path.name != "correlated_sampler_runtime_diagnostic.json"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def version(package: str) -> str | None:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def git_head() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
    except Exception:
        return None


def main() -> int:
    environment = {
        "python": sys.version,
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "qiskit": version("qiskit"),
        "qiskit_aer": version("qiskit-aer"),
        "cuda_quantum": version("cuda-quantum"),
    }
    for artifact in ARTIFACTS:
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        raw_sample = artifact.with_suffix(".npz")
        before_hash = sha256(artifact)
        payload["provenance"] = {
            "source_commit_at_enrichment": git_head(),
            "command": " ".join(sys.argv),
            "environment": environment,
            "raw_sample_archive": str(raw_sample.relative_to(ROOT)),
            "raw_sample_archive_sha256": sha256(raw_sample) if raw_sample.exists() else None,
            "pre_enrichment_artifact_sha256": before_hash,
            "provider_calls": 0,
            "new_emulator_hqc": 0,
            "new_physical_hqc": 0,
            "decoder_status": "corrected_cudaq_q0_first_count_order_with_asymmetric_test",
        }
        artifact.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PROVENANCE_ENRICHED", "artifacts": [str(p.relative_to(ROOT)) for p in ARTIFACTS]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
