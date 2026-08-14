"""Small integrity replay for the tracked Dice export artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    json_files = [
        ROOT / "results/qat_phase_b5_2fe2s/global_state.json",
        ROOT / "results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json",
        ROOT / "results/qat_phase_b5_2fe2s/correlations/dice_support_correlation_graph.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_screen.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_reference_edge_screen.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_correlation_sampler_runtime_diagnostic.json",
    ]
    for path in json_files:
        json.loads(path.read_text(encoding="utf-8"))
    binary = ROOT / "results/qat_phase_b5_2fe2s/dice/dets.bin"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    manifest = json.loads((ROOT / "results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json").read_text(encoding="utf-8"))
    if digest != manifest["source_sha256"]:
        raise SystemExit(f"Dice hash mismatch: {digest} != {manifest['source_sha256']}")
    print(json.dumps({"status": "JSON_AND_DICE_HASH_PASS", "state": json.loads(json_files[0].read_text())["state"], "dice_sha256": digest, "record_count": manifest["count"]}, indent=2))


if __name__ == "__main__":
    main()
