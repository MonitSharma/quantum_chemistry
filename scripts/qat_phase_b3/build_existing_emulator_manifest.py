#!/usr/bin/env python3
"""Build an exact, source-grounded manifest for reusable emulator arrays."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HIST = ROOT / "results/budget_sqd_2fe2s"
OUT = ROOT / "results/qat_phase_b3_2fe2s/emulator_existing/EXISTING_EMULATOR_MANIFEST.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def array_metadata(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as data:
        key = data.files[0]
        arr = np.asarray(data[key])
    return {
        "array_key": key,
        "shape": list(arr.shape),
        "dtype": str(arr.dtype),
        "binary": bool(np.isin(arr, [0, 1]).all()),
        "array_sha256": hashlib.sha256(arr.tobytes(order="C")).hexdigest(),
    }


def rows_for(name: str, key: str) -> list[dict]:
    payload = json.loads((HIST / name).read_text())
    return payload.get(key, [])


def main() -> int:
    sources: list[tuple[str, list[dict]]] = [
        ("results/budget_sqd_2fe2s/helios_1e_jobs.json", rows_for("helios_1e_jobs.json", "completed_jobs")),
        ("results/budget_sqd_2fe2s/helios_1e_phase2_jobs.json", rows_for("helios_1e_phase2_jobs.json", "jobs")),
        ("results/budget_sqd_2fe2s/helios_1e_phase3_jobs.json", rows_for("helios_1e_phase3_jobs.json", "jobs")),
    ]
    rows = []
    for manifest, source_rows in sources:
        for source in source_rows:
            status = str(source.get("status", source.get("state", "completed"))).lower()
            if status not in {"completed", "complete", "success", "succeeded"}: continue
            sample_path = source.get("sample_path") or source.get("raw_path")
            if not sample_path and source.get("job_identity"):
                sample_path = f"results/budget_sqd_2fe2s/helios_1e_phase3_raw_samples/{source['job_identity']}_samples.npz"
            if not sample_path: continue
            path = ROOT / sample_path
            if not path.is_file(): continue
            meta = array_metadata(path)
            rows.append({
                "device": "Helios-1E",
                "source_manifest": manifest,
                "sample_path": sample_path,
                "sample_sha256": sha256(path),
                "bytes": path.stat().st_size,
                "candidate_id": source.get("candidate_id", source.get("variant_id")),
                "variant_id": source.get("variant_id"),
                "job_identity": source.get("job_identity"),
                "job_reference": source.get("job_ref", source.get("nexus_reference")),
                "shots": source.get("shots"),
                "predicted_hqc": source.get("predicted_hqc"),
                "actual_hqc": source.get("actual_hqc", source.get("observed_hqc")),
                "source_sha256": source.get("source_sha256"),
                "parameter_hash": source.get("parameter_hash"),
                "hugr_sha256": source.get("hugr_sha256", source.get("hugr_hash")),
                "raw_response_sha256": source.get("raw_response_sha256"),
                "noise_metadata": source.get("noise_metadata", "preserved in source manifest/raw response when present"),
                **meta,
            })
    rows.sort(key=lambda row: row["sample_path"])
    payload = {
        "schema_version": 2,
        "stratum": "historical_emulator_only",
        "device": "Helios-1E",
        "source_manifests": [manifest for manifest, _ in sources],
        "completed_archive_count": len(rows),
        "new_emulator_jobs": 0,
        "new_emulator_HQC": 0,
        "physical_execute_count": 0,
        "format": "samples:(shots,40):uint8; binary; common sector (15,15)",
        "candidate_hash_policy": "candidate, source, parameter, and HUGR hashes are copied from source manifests; Phase-3 job identity is retained as the archive key",
        "noise_metadata_policy": "source metadata is copied when available and never synthesized",
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    dynamic_dir = ROOT / "results/qat_phase_b3_2fe2s/experiments_strict/emulator_existing_dynamic"
    dynamic_rows = []
    for path in sorted(dynamic_dir.glob("emu_*.json")):
        item = json.loads(path.read_text())
        dynamic_rows.append({
            "label": item.get("label", path.stem),
            "final_energy_Eh": item.get("final_energy_Eh"),
            "error_vs_HCI_mHa": item.get("error_vs_tracker_hci_mHa"),
            "final_space_size": item.get("final_space_size"),
            "wall_time_s": item.get("wall_time_s", item.get("wall_time_s_including_final_solve")),
            "cpu_user_s": item.get("cpu_user_s", 0),
            "cpu_system_s": item.get("cpu_system_s", 0),
            "settings": item.get("settings", {}),
            "source_json": str(path.relative_to(ROOT)),
            "physical_execute_count": 0,
            "new_emulator_job_count": 0,
        })
    transfer_path = ROOT / "results/qat_phase_b3_2fe2s/experiments_strict/emulator_existing_dynamic/manifest_and_results.json"
    transfer_path.parent.mkdir(parents=True, exist_ok=True)
    transfer_path.write_text(json.dumps({"schema_version": 2, "stratum": "historical_emulator_generation2_100_shot_transfer", "rows": dynamic_rows, "count": len(dynamic_rows), "source_inventory_count": len(rows), "physical_execute_count": 0, "new_emulator_job_count": 0, "new_emulator_hqc": 0}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"completed_archive_count": len(rows), "output": str(OUT.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
