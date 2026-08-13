"""Summarize bounded zero-HQC structured-recovery variants."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECOVERY = ROOT / "results/qat_phase_b5_2fe2s/recovery"
OUTPUT = RECOVERY / "canonical_lucj_structured_recovery_axis_screen.json"
VARIANTS = (
    "canonical_lucj_structured_recovery.json",
    "canonical_lucj_structured_recovery_core99.json",
    "canonical_lucj_structured_recovery_en_core99.json",
    "canonical_lucj_structured_recovery_en_core99_batch25.json",
    "canonical_lucj_structured_recovery_en_core99_batch100.json",
    "canonical_lucj_structured_recovery_en_core99_batch200.json",
    "canonical_lucj_structured_recovery_2k_en_core149_batch100.json",
)


def payload_hash(payload: dict) -> str:
    unhashed = dict(payload)
    unhashed["output_sha256"] = None
    return hashlib.sha256((json.dumps(unhashed, indent=2, sort_keys=True) + "\n").encode("utf-8")).hexdigest()


def main() -> int:
    variants = []
    for name in VARIANTS:
        path = RECOVERY / name
        data = json.loads(path.read_text(encoding="utf-8"))
        for run in data.get("runs", []):
            variants.append({
                "artifact": str(path.relative_to(ROOT)),
                "artifact_payload_sha256": data.get("output_sha256"),
                "method": run["method"],
                "target_size": run["target_size"],
                "batch_size": run["batch_size"],
                "coefficient_core": run["coefficient_core"],
                "max_iterations": run["max_iterations"],
                "terminal_energy_Eh": run["terminal_energy_Eh"],
                "terminal_residual_norm": run["terminal_residual_norm"],
                "returned_basis_size": run["returned_basis_size"],
                "status": run["status"],
                "source_commit": data.get("source_commit"),
            })
    complete = [row for row in variants if row["status"] == "RECOVERED" and row["returned_basis_size"] == row["target_size"]]
    best = min(complete, key=lambda row: row["terminal_energy_Eh"])
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_AXIS_SCREEN",
        "system": "2fe_2s_30e_20o",
        "sample_source": "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_1k.npz",
        "quantum_proposal_frozen": True,
        "provider_calls": 0,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "variants": variants,
        "best_variant": best,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "output_hash_scope": "canonical JSON payload with output_sha256=null",
        "output_sha256": None,
    }
    payload["output_sha256"] = payload_hash(payload)
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "variant_count": len(variants), "best": best}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
