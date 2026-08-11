"""Prepare a nonsecret, read-only Quantinuum support package from local evidence."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
FORENSICS = CAMPAIGN / "forensics_v1"
OUT = CAMPAIGN / "provider_support_package"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = OUT / "nonsecret_metadata"
    meta.mkdir(exist_ok=True)
    sources = {
        "hf_job_response.json": CAMPAIGN / "controls" / "hf" / "provider_metadata" / "nexus_job_response.json",
        "hf_result_response.json": CAMPAIGN / "controls" / "hf" / "provider_metadata" / "nexus_result_response.json",
        "hf_analysis.json": CAMPAIGN / "controls" / "hf" / "analysis.json",
        "measurement_map.json": FORENSICS / "measurement_map.json",
        "hf_circuit_audit.json": FORENSICS / "circuit_audit" / "hf_circuit_audit.json",
        "circuit_lineage.json": FORENSICS / "circuit_lineage.json",
        "environment_versions.json": CAMPAIGN / "smoke" / "environment" / "versions.json",
    }
    for name, source in sources.items():
        shutil.copy2(source, meta / name)
    shutil.copy2(FORENSICS / "hf_invalid_bit_events.csv", OUT / "error_bit_table.csv")
    job = load(sources["hf_job_response.json"])
    result = load(sources["hf_result_response.json"])
    analysis = load(sources["hf_analysis.json"])
    attrs = job["data"]["attributes"]
    result_attrs = result["data"]["attributes"]
    status = attrs["status"]
    backend = attrs["definition"]["backend_config"]
    result_id = result["data"]["id"]
    files = {}
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "support_manifest.json":
            files[str(path.relative_to(OUT))] = sha(path)
    manifest = {
        "schema_version": 1,
        "status": "SUPPORT_PACKAGE_READY",
        "prepared_utc": datetime.now(timezone.utc).isoformat(),
        "read_only_preparation": True,
        "contains_credentials": False,
        "job_reference": "5a3607ce-662d-4513-a087-f8659e0411e1",
        "circuit_reference": "7febdef8-d828-43ce-a950-9a915cedf47f",
        "result_reference": result_id,
        "device": backend.get("device_name"),
        "execution_interval_utc": {
            "created": attrs["timestamps"].get("created"),
            "submitted": status.get("submitted_time"),
            "completed": status.get("completed_time"),
        },
        "requested_shots": analysis["requested_shots"],
        "returned_shots": analysis["returned_shots"],
        "bits_per_shot": analysis["bits_per_shot"],
        "particle_sector_valid": analysis["particle_valid_shots"],
        "exact_hf_recovery": analysis["hf_exact_recovery_count"],
        "invalid_one_bit_events": len(analysis["invalid_sector_rows"]),
        "actual_hqc": analysis["actual_hqc"],
        "backend_config": backend,
        "software_versions": load(sources["environment_versions.json"]).get("package_versions", {}),
        "raw_provider_metadata_sha256": {
            "job": sha(sources["hf_job_response.json"]),
            "result": sha(sources["hf_result_response.json"]),
        },
        "support_files_sha256": files,
        "secret_scan": {
            "patterns_checked": ["Bearer", "api_key", "access_token", "client_secret", "BEGIN PRIVATE KEY"],
            "matches": [],
            "status": "PASS",
        },
        "manual_submission_only": True,
    }
    (OUT / "support_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "# Quantinuum H2-1 HF support package\n\n"
        "This package is prepared for manual provider support correspondence. It contains nonsecret job/result metadata, the locally reconstructed measurement map, the circuit audit, exact one-bit error events, and hashes for provenance. No credentials or authentication material are included, and no message or ticket was sent automatically.\n\n"
        "The scientific request is limited to H2-1 execution/calibration and result-format interpretation. It does not ask Quantinuum to interpret the quantum-chemistry result. See `support_manifest.json` for identifiers and hashes.\n", encoding="utf-8")
    # Scan the finished package, excluding the manifest's own pattern list.
    patterns = [re.compile(pattern, re.IGNORECASE) for pattern in (r"bearer\s+", r"api[_-]?key", r"access[_-]?token", r"client[_-]?secret", r"-----BEGIN\s+(?:RSA|EC|OPENSSH)?\s*PRIVATE KEY")]
    matches = []
    for path in OUT.rglob("*"):
        if not path.is_file() or path.name == "support_manifest.json":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            if pattern.search(text):
                matches.append({"file": str(path.relative_to(OUT)), "pattern": pattern.pattern})
    if matches:
        raise RuntimeError(f"secret scan failed: {matches}")
    print(json.dumps({"status": "SUPPORT_PACKAGE_READY", "files": len(files), "secret_scan": "PASS", "result_reference": result_id}))


if __name__ == "__main__":
    main()
