"""Helios-1SC-only costing for the frozen [2Fe-2S] 40-qubit candidate.

There is intentionally no execute path in this program.  It verifies all
frozen hashes, compiles the saved Guppy source locally, uploads the HUGR, and
queries cost anchors.  The output proposes a hardware shot cap whose 5% margin
fits inside 1,000 HQC; a separate explicit user approval is still mandatory.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temporary, path)


def parse_shots(text: str) -> list[int]:
    values = sorted({int(item) for item in text.split(",") if item.strip()})
    if not values or values[0] < 1:
        raise argparse.ArgumentTypeError("shots must be positive")
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shots", type=parse_shots, default=parse_shots("1,10,50,100"))
    parser.add_argument("--project", default="mettleq-fe2s2-cost")
    parser.add_argument("--hardware-cap-hqc", type=float, default=1000.0)
    parser.add_argument("--cost-margin", type=float, default=1.05)
    args = parser.parse_args()

    manifest_path = args.manifest.expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate = manifest["frozen_candidate"]
    if candidate["n_qubits"] != 40 or candidate["n2_angles_reused"]:
        raise RuntimeError("Manifest is not the molecule-specific frozen 40q candidate")
    files = {
        "system_npz": Path(candidate["system_npz"]),
        "amplitude_npz": Path(candidate["amplitude_npz"]),
        "operator_npz": Path(candidate["operator_npz"]),
        "qpy": Path(candidate["qpy"]),
        "guppy_source": Path(candidate["guppy_source"]),
    }
    for label, path in files.items():
        observed = sha256_file(path)
        expected = candidate[f"{label}_sha256"]
        if observed != expected:
            raise RuntimeError(f"{label} hash mismatch: {observed} != {expected}")

    source_path = files["guppy_source"]
    spec = importlib.util.spec_from_file_location("_fe2s2_frozen_guppy", source_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import {source_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    package = module.main.compile()
    package_hash = hashlib.sha256(package.to_bytes()).hexdigest()

    import qnexus as qnx

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    reference = qnx.hugr.upload(
        package,
        name=f"fe2s2-40q-spanning-r1-{candidate['circuit_sha256'][:12]}",
        project=project,
    )
    estimates = qnx.hugr.cost_confidence(
        programs=[reference] * len(args.shots),
        n_shots=args.shots,
        project=project,
        system_name="Helios-1",
    )
    costs = [
        {
            "shots": shots,
            "predicted_hqc": float(estimate),
            "confidence_percent": float(confidence),
            "predicted_with_margin_hqc": float(estimate) * args.cost_margin,
        }
        for shots, (estimate, confidence) in zip(args.shots, estimates)
    ]
    if len(costs) > 1:
        marginal = (
            costs[-1]["predicted_hqc"] - costs[0]["predicted_hqc"]
        ) / (costs[-1]["shots"] - costs[0]["shots"])
        overhead = costs[0]["predicted_hqc"] - marginal * costs[0]["shots"]
        fit_shots = math.floor(
            (args.hardware_cap_hqc / args.cost_margin - overhead) / marginal
        )
        # Do not extrapolate beyond the largest syntax-checked/costed anchor.
        recommended_shots = max(0, min(fit_shots, costs[-1]["shots"]))
    else:
        marginal = None
        overhead = None
        recommended_shots = (
            costs[0]["shots"]
            if costs[0]["predicted_with_margin_hqc"] <= args.hardware_cap_hqc
            else 0
        )
    payload = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "Helios-1SC syntax/cost only; no execute function exists",
        "manifest": {
            "path": str(manifest_path),
            "sha256": sha256_file(manifest_path),
        },
        "candidate": {
            "label": candidate["label"],
            "n_qubits": candidate["n_qubits"],
            "two_qubit_gates_prefusion": candidate["two_qubit_gates_prefusion"],
            "circuit_sha256": candidate["circuit_sha256"],
            "hugr_package_sha256": package_hash,
        },
        "costs": costs,
        "linear_fit": {
            "fixed_overhead_hqc": overhead,
            "marginal_hqc_per_shot": marginal,
        },
        "hardware_launch_envelope": {
            "hard_total_cap_hqc": args.hardware_cap_hqc,
            "cost_margin": args.cost_margin,
            "recommended_max_shots": recommended_shots,
            "authorized": False,
            "approval_required": (
                "Explicit user approval of the exact circuit hash, scientific "
                "purpose, predicted cost and hard cap is required before execution."
            ),
        },
    }
    output = args.output.expanduser().resolve()
    atomic_json(output, payload)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
