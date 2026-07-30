"""Fail-closed Helios-1E MPS smoke runner for frozen 24q/28q N2 finalists.

Dry-run is the default and performs no Nexus mutation. Submission requires both
``--stage submit`` and the literal approval token ``HELIOS-1E-MPS-10``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))

from run_n2_spanning_helios import (
    atomic_json,
    atomic_npz,
    jsonable,
    qsys_shots,
    sha256_file,
    valid_sector_pct,
)

APPROVAL_TOKEN = "HELIOS-1E-MPS-10"
DEFAULT_CHI = 256
DEFAULT_ZERO_THRESHOLD = 1e-12


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def compile_source(path: Path) -> tuple[Any, str]:
    # Match the cost runner's module identity so HUGR serialization is stable.
    spec = importlib.util.spec_from_file_location(
        f"_n2_finalist_{path.stem}", path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import generated Guppy source {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    package = module.main.compile()
    import hashlib

    return package, hashlib.sha256(package.to_bytes()).hexdigest()


def build_config(qnx: Any, chi: int, zero_threshold: float) -> Any:
    simulator = qnx.models.MatrixProductStateSimulator(
        backend="auto",
        precision=64,
        chi=chi,
        zero_threshold=zero_threshold,
    )
    return qnx.models.HeliosConfig(
        system_name="Helios-1E",
        emulator_config=qnx.models.HeliosEmulatorConfig(
            simulator=simulator,
            error_model=qnx.models.NoErrorModel(),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument("--size", choices=["24q", "28q"], required=True)
    parser.add_argument("--stage", choices=["dry-run", "submit"], default="dry-run")
    parser.add_argument("--approve-submit", default="")
    parser.add_argument("--shots", type=int, default=10)
    parser.add_argument("--chi", type=int, default=DEFAULT_CHI)
    parser.add_argument("--zero-threshold", type=float, default=DEFAULT_ZERO_THRESHOLD)
    parser.add_argument("--cost-margin", type=float, default=1.05)
    parser.add_argument("--hard-cap-hqc", type=float)
    parser.add_argument("--project", default="mettleq-n2-finalist-mps-smoke")
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    if args.shots != 10:
        raise RuntimeError("This smoke runner is hard-limited to exactly 10 shots")
    if args.chi < 1:
        raise ValueError("--chi must be positive")
    if not 0 < args.zero_threshold <= 1:
        raise ValueError("--zero-threshold must be in (0,1]")
    if args.cost_margin < 1:
        raise ValueError("--cost-margin must be >=1")

    analysis_dir = args.analysis_dir.expanduser().resolve()
    cost_dir = analysis_dir / "helios_finalist_costs"
    cost_path = cost_dir / "HELIOS_FINALIST_COSTS.json"
    costs = json.loads(cost_path.read_text(encoding="utf-8"))
    finalist = next(row for row in costs["finalists"] if row["size"] == args.size)
    source_path = Path(finalist["guppy_source"]["path"])
    if sha256_file(source_path) != finalist["guppy_source"]["sha256"]:
        raise RuntimeError("Frozen Guppy source hash mismatch")
    package, package_hash = compile_source(source_path)
    if package_hash != finalist["hugr_package_sha256"]:
        raise RuntimeError("Frozen HUGR package hash mismatch")
    anchor = next(
        row for row in finalist["nexus"]["costs"] if row["shots"] == args.shots
    )
    predicted = float(anchor["predicted_hqc"])
    max_cost = predicted * args.cost_margin
    default_hard_cap = 55.0 if args.size == "24q" else 95.0
    hard_cap = (
        float(args.hard_cap_hqc)
        if args.hard_cap_hqc is not None
        else default_hard_cap
    )
    if max_cost > hard_cap:
        raise RuntimeError(
            f"Cost gate failed: proposed {max_cost:.3f} > cap {hard_cap:.3f} HQC"
        )

    import qnexus as qnx

    config = build_config(qnx, args.chi, args.zero_threshold)
    prep = {
        "prepared_utc": utc_now(),
        "mode": "dry-run" if args.stage == "dry-run" else "submission-preflight",
        "size": args.size,
        "shots": args.shots,
        "candidate_id": finalist["candidate_id"],
        "candidate_parameters_sha256": finalist["candidate_artifact"][
            "parameters_sha256"
        ],
        "frozen_circuit_sha256": finalist["frozen_circuit_sha256"],
        "execution_circuit_sha256": finalist["execution_circuit_sha256"],
        "two_qubit_gates_prefusion": finalist["two_qubit_gates_prefusion"],
        "guppy_source": finalist["guppy_source"],
        "hugr_package_sha256": package_hash,
        "emitter_preflight": finalist["emitter_preflight"],
        "backend_config": jsonable(config),
        "approximation_semantics": {
            "exact_statevector": False,
            "precision_bits": 64,
            "maximum_bond_dimension_chi": args.chi,
            "zero_threshold": args.zero_threshold,
            "truncation_fidelity": None,
            "meaning": (
                "The state is truncated whenever a virtual bond would exceed "
                "chi; amplitudes below zero_threshold are also discarded. "
                "This smoke validates execution and sector behavior, not an "
                "unbiased energy or exact emulator reference."
            ),
        },
        "cost_gate": {
            "source": str(cost_path),
            "source_sha256": sha256_file(cost_path),
            "predicted_hqc": predicted,
            "confidence_pct": anchor["confidence_pct"],
            "margin": args.cost_margin,
            "max_cost_hqc": max_cost,
            "hard_cap_hqc": hard_cap,
            "passed": True,
        },
        "remote_sc_config_validation": {
            "performed": False,
            "reason": (
                "qnexus 0.46 compile accepts CircuitRef only, while the finalist "
                "is HUGR; cost_confidence validates HUGR/system cost but has no "
                "backend_config argument. Testing the MPS configuration remotely "
                "would therefore require an execute-job submission."
            ),
        },
        "schema_validation": "passed",
        "remote_action_completed": False,
    }
    prep_path = cost_dir / f"HELIOS_MPS_SMOKE_{args.size}_PREP.json"
    atomic_json(prep_path, prep)
    print(json.dumps(prep, indent=2))
    if args.stage == "dry-run":
        print(f"Dry-run complete; no Nexus resource was created. Wrote {prep_path}")
        return
    if args.approve_submit != APPROVAL_TOKEN:
        raise RuntimeError(
            f"Submission requires --approve-submit {APPROVAL_TOKEN}"
        )

    manifest_path = cost_dir / "HELIOS_MPS_SMOKE_MANIFEST.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"schema_version": 1, "stages": {}}
    )
    key = f"{args.size}_ideal_mps_chi{args.chi}_10"
    previous = manifest["stages"].get(key)
    if previous and previous.get("status") in {"submitting", "submitted", "completed"}:
        raise RuntimeError(f"{key} is already {previous['status']}; refusing duplicate")

    project = qnx.projects.get_or_create(name=args.project)
    reference = qnx.hugr.upload(
        package,
        name=f"n2-{args.size}-mps-smoke-{package_hash[:12]}",
        project=project,
    )
    submission = {
        **prep,
        "submitted_utc": utc_now(),
        "status": "submitting",
        "project": jsonable(project),
        "hugr_ref": jsonable(reference),
    }
    manifest["stages"][key] = submission
    manifest["updated_utc"] = utc_now()
    atomic_json(manifest_path, manifest)
    job = qnx.start_execute_job(
        programs=[reference],
        n_shots=[10],
        n_qubits=[int(args.size[:-1])],
        max_cost=[max_cost],
        backend_config=config,
        name=f"n2-{args.size}-ideal-mps-chi{args.chi}-10",
        description="Explicitly approved frozen N2 finalist MPS smoke",
        project=project,
    )
    submission["job_ref"] = jsonable(job)
    submission["status"] = "submitted"
    submission["remote_action_completed"] = True
    manifest["stages"][key] = submission
    manifest["updated_utc"] = utc_now()
    atomic_json(manifest_path, manifest)
    print(json.dumps(submission, indent=2))
    if not args.wait:
        return

    qnx.jobs.wait_for(job)
    result_refs = qnx.jobs.results(job)
    shots = qsys_shots(result_refs[0].download_result(), int(args.size[:-1]))
    raw_path = cost_dir / f"helios_1e_{args.size}_ideal_mps_chi{args.chi}_10.npz"
    atomic_npz(raw_path, shots=shots)
    nelec = tuple(finalist["system"]["nelec"])
    completed = {
        **submission,
        "status": "completed",
        "completed_utc": utc_now(),
        "result_refs": jsonable(result_refs),
        "observed_shots": int(len(shots)),
        "valid_sector_pct": valid_sector_pct(
            shots, int(args.size[:-1]) // 2, nelec
        ),
        "raw_samples": {"path": str(raw_path), "sha256": sha256_file(raw_path)},
    }
    manifest["stages"][key] = completed
    manifest["updated_utc"] = utc_now()
    atomic_json(manifest_path, manifest)
    print(json.dumps(completed, indent=2))


if __name__ == "__main__":
    main()
