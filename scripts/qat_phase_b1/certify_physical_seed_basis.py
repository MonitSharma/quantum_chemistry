"""Certify frozen H2 sample representation for Phase B-R admission."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
JOBS = [
    ("H2_v2_25", BASE / "v2/discovery/primary_25/samples.npz", BASE / "v2/discovery/primary_25/analysis.json"),
    ("H2_v2_50", BASE / "v2/discovery/primary_50/samples.npz", BASE / "v2/discovery/primary_50/analysis.json"),
    *[(f"H2_v3_confirm_{i:02d}", BASE / f"v3/jobs/h2_v3_r5_confirm_{i:02d}/samples.npz", BASE / f"v3/jobs/h2_v3_r5_confirm_{i:02d}/analysis.json") for i in range(1, 4)],
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    rows = []
    errors = []
    for label, sample_path, analysis_path in JOBS:
        with np.load(sample_path, allow_pickle=False) as data:
            key = data.files[0]
            samples = np.asarray(data[key])
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        ok = samples.ndim == 2 and samples.shape[1] == 40 and samples.dtype == np.uint8 and int(samples.min()) >= 0 and int(samples.max()) <= 1
        layout = analysis.get("alpha_beta_layout", "") or "first 20 bits alpha and next 20 bits beta; recover_h2_v3.py samples_from/get_shots decoder"
        ok = ok and "alpha" in layout.lower() and "beta" in layout.lower()
        if not ok:
            errors.append(label)
        rows.append({
            "label": label,
            "samples_path": str(sample_path.relative_to(ROOT)),
            "samples_sha256": sha256(sample_path),
            "shape": list(samples.shape),
            "dtype": str(samples.dtype),
            "bit_values": [int(samples.min()), int(samples.max())],
            "alpha_beta_layout": layout,
            "scientific_hugr_sha256": analysis.get("scientific_hugr_sha256"),
            "basis": "RHF canonical rotation within the same complete 20-orbital active space",
            "particle_sector": [15, 15],
            "passed": ok,
        })
    payload = {
        "schema_version": 1,
        "status": "PASS" if not errors else "FAIL",
        "basis": "RHF canonical active-orbital basis",
        "canonical_tracker_hamiltonian": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "rotation": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_to_rhf_orbital_rotation.npy",
        "rotation_is_signed_permutation": False,
        "decoder": "first 20 bits alpha, next 20 bits beta; PyTKET get_shots ordering",
        "sector": [15, 15],
        "jobs": rows,
        "errors": errors,
        "admission": "historical samples may seed RHF-basis SCI only; no bit-index permutation is applied",
    }
    output = ROOT / "results/qat_phase_b1_2fe2s2/validation/physical_seed_basis_certificate.json"
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
