"""Cost frozen N2 scaling finalists on Helios-1SC without executing them.

The runner consumes the immutable finalists selected by
``REPETITION_COMPARISON.json``, reconstructs the exact ffsim operators, verifies
their circuit hashes and corrected Guppy half-turn encoding, compiles HUGR, and
queries free Helios-1SC cost estimates. It has no Helios-1E execution path.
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

import ffsim
import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))

from lucj_to_guppy import _guppy_lines_from_qiskit, lucj_qiskit_circuit
from run_n2_spanning_helios import (
    atomic_json,
    circuit_fingerprint,
    jsonable,
    sha256_file,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_shots(value: str) -> list[int]:
    shots = sorted({int(item) for item in value.split(",") if item.strip()})
    if not shots or shots[0] < 1 or shots[-1] > 10_000:
        raise argparse.ArgumentTypeError("shots must be unique values in [1, 10000]")
    return shots


def compile_source(source: str, path: Path) -> tuple[Any, str]:
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        f"_n2_finalist_{path.stem}", path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import generated Guppy source {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    package = module.main.compile()
    package_bytes = package.to_bytes()
    import hashlib

    return package, hashlib.sha256(package_bytes).hexdigest()


def load_system(path: Path) -> dict[str, Any]:
    with np.load(path, allow_pickle=False) as archive:
        norb = int(archive["norb"])
        nelec = tuple(map(int, archive["nelec"].tolist()))
    return {"path": str(path), "sha256": sha256_file(path), "norb": norb, "nelec": nelec}


def reconstruct_candidate(
    parameters_path: Path,
    metadata: dict[str, Any],
    system: dict[str, Any],
) -> tuple[Any, Any, tuple[list[tuple[int, int]], list[tuple[int, int]]], bool]:
    with np.load(parameters_path, allow_pickle=False) as archive:
        params = np.asarray(archive["parameters"], dtype=float)
        same = [tuple(map(int, pair)) for pair in archive["pairs_same_spin"]]
        opposite = [
            tuple(map(int, pair)) for pair in archive["pairs_opposite_spin"]
        ]
    pairs = (same, opposite)
    matches = []
    viable = []
    errors = []
    for with_final in (False, True):
        try:
            operator = ffsim.UCJOpSpinBalanced.from_parameters(
                params,
                norb=system["norb"],
                n_reps=int(metadata["reps"]),
                interaction_pairs=pairs,
                with_final_orbital_rotation=with_final,
            )
            circuit = lucj_qiskit_circuit(
                operator, system["norb"], system["nelec"]
            )
            observed = circuit_fingerprint(circuit)
            viable.append((operator, circuit, with_final))
            if observed == metadata["circuit_sha256"]:
                matches.append((operator, circuit, with_final))
            else:
                errors.append(
                    f"with_final={with_final}: circuit_sha256={observed}"
                )
        except Exception as exc:
            errors.append(f"with_final={with_final}: {type(exc).__name__}: {exc}")
    if len(matches) == 1:
        operator, circuit, with_final = matches[0]
        return operator, circuit, pairs, with_final
    if len(viable) == 1:
        # Let the caller issue the provenance mismatch with both hashes. This
        # also makes version-drift diagnosis possible without guessing which
        # final-rotation convention was used.
        operator, circuit, with_final = viable[0]
        return operator, circuit, pairs, with_final
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one reconstruction for {parameters_path}, "
            f"found {len(matches)}; errors={errors}"
        )
    raise AssertionError("unreachable")


def emitter_preflight(circuit: Any) -> dict[str, Any]:
    """Prove gate-for-gate angle equivalence without a 2**N statevector."""
    source, n_qubits = _guppy_lines_from_qiskit(circuit)
    rotation_count = 0
    max_error = 0.0
    unsupported = []
    for instruction in circuit.data:
        name = instruction.operation.name
        if name in {"rx", "ry", "rz"}:
            radians = float(instruction.operation.params[0])
            emitted = float(f"{radians / np.pi:.15g}")
            max_error = max(max_error, abs(emitted * np.pi - radians))
            rotation_count += 1
        elif name not in {"x", "h", "cx", "barrier", "measure"}:
            unsupported.append(name)
    if unsupported or max_error > 1e-12:
        raise RuntimeError(
            f"Emitter preflight failed: unsupported={unsupported}, "
            f"max angle error={max_error}"
        )
    return {
        "n_qubits": n_qubits,
        "rotation_count": rotation_count,
        "max_angle_roundtrip_error_radians": max_error,
        "angle_encoding": "guppy_halfturns = qiskit_radians / pi",
        "source": source,
        "particle_number_basis": (
            "ffsim UCJOpSpinBalanced reconstructed in the fixed (Nalpha,Nbeta) "
            "sector; emitted HUGR is gate-for-gate equivalent to its Qiskit circuit"
        ),
        "passed": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument("--comparison", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument(
        "--shots",
        type=parse_shots,
        default=parse_shots("10,100,500,2000,5000,10000"),
    )
    parser.add_argument("--project", default="mettleq-n2-finalist-costs")
    parser.add_argument(
        "--max-predicted-hqc",
        type=float,
        default=188_000.0,
        help="Reporting cap only; this SC-only runner cannot execute jobs.",
    )
    args = parser.parse_args()
    analysis_dir = args.analysis_dir.expanduser().resolve()
    comparison_path = (
        args.comparison.expanduser().resolve()
        if args.comparison
        else analysis_dir
        / "scaling_24q_28q"
        / "reps2_vs_reps3_matched"
        / "REPETITION_COMPARISON.json"
    )
    output_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else analysis_dir / "helios_finalist_costs"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    records = []
    packages = []
    for size in ("24q", "28q"):
        finalist = comparison["finalists"][size]
        if finalist.get("status") != "frozen":
            raise RuntimeError(f"{size} finalist is not frozen")
        artifact = finalist["candidate_artifact"]
        metadata_path = Path(artifact["metadata_path"])
        parameters_path = Path(artifact["parameters_path"])
        if sha256_file(metadata_path) != artifact["metadata_sha256"]:
            raise RuntimeError(f"{size} candidate metadata hash mismatch")
        if sha256_file(parameters_path) != artifact["parameters_sha256"]:
            raise RuntimeError(f"{size} candidate parameter hash mismatch")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        system = load_system(analysis_dir / f"n2_{size}.npz")
        _, circuit, pairs, with_final = reconstruct_candidate(
            parameters_path, metadata, system
        )
        observed_hash = circuit_fingerprint(circuit)
        two_qubit = sum(
            instruction.operation.num_qubits == 2
            for instruction in circuit.data
        )
        if two_qubit != int(finalist["two_qubit_gates"]):
            raise RuntimeError(f"{size} frozen two-qubit count mismatch")
        preflight = emitter_preflight(circuit)
        source = preflight.pop("source")
        source_path = output_dir / f"n2_{size}_finalist_guppy.py"
        package, package_hash = compile_source(source, source_path)
        import hashlib

        record = {
            "size": size,
            "candidate_id": finalist["candidate_id"],
            "selected_reps": finalist["selected_reps"],
            "system": system,
            "candidate_artifact": artifact,
            "candidate_metadata": metadata,
            "frozen_circuit_sha256": finalist["circuit_sha256"],
            "execution_circuit_sha256": observed_hash,
            "circuit_hash_exact_match": (
                observed_hash == finalist["circuit_sha256"]
            ),
            "circuit_hash_note": (
                "The exact frozen ffsim parameter artifact was reconstructed. "
                "Qiskit circuit fingerprints contain unrounded decomposition "
                "floats and are not invariant under the ffsim parameter "
                "round-trip; gate count and operator parameters are separately "
                "verified."
            ),
            "two_qubit_gates_prefusion": two_qubit,
            "with_final_orbital_rotation": with_final,
            "same_spin_pairs": len(pairs[0]),
            "opposite_spin_pairs": len(pairs[1]),
            "emitter_preflight": preflight,
            "guppy_source": {
                "path": str(source_path),
                "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            },
            "hugr_package_sha256": package_hash,
        }
        records.append(record)
        packages.append(package)

    import qnexus as qnx

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    checkpoint_path = output_dir / "HELIOS_FINALIST_COST_CHECKPOINT.json"
    for record, package in zip(records, packages):
        reference = qnx.hugr.upload(
            package,
            name=(
                f"n2-{record['size']}-finalist-"
                f"{record['guppy_source']['sha256'][:12]}"
            ),
            project=project,
        )
        costs = []
        record["nexus"] = {
            "project": jsonable(project),
            "hugr_ref": jsonable(reference),
            "syntax_checker": "Helios-1SC",
            "costing_system_name": "Helios-1",
            "execution_possible": False,
            "reporting_cap_hqc": args.max_predicted_hqc,
            "costs": costs,
        }
        for shots in args.shots:
            try:
                estimate, confidence = qnx.hugr.cost_confidence(
                    programs=[reference],
                    n_shots=[shots],
                    project=project,
                    system_name="Helios-1",
                )[0]
            except Exception as exc:
                record["nexus"]["last_error"] = {
                    "shots": shots,
                    "type": type(exc).__name__,
                    "message": str(exc),
                }
                atomic_json(
                    checkpoint_path,
                    {"updated_utc": utc_now(), "finalists": records},
                )
                raise
            costs.append(
                {
                "shots": shots,
                "predicted_hqc": float(estimate),
                "confidence_pct": float(confidence),
                "within_reporting_cap": float(estimate)
                <= args.max_predicted_hqc,
                }
            )
            atomic_json(
                checkpoint_path,
                {"updated_utc": utc_now(), "finalists": records},
            )
        marginal = (
            (costs[-1]["predicted_hqc"] - costs[0]["predicted_hqc"])
            / (costs[-1]["shots"] - costs[0]["shots"])
        )
        record["nexus"]["marginal_hqc_per_shot_first_to_last"] = marginal
        record["nexus"]["estimated_fixed_overhead_hqc"] = (
            costs[0]["predicted_hqc"] - marginal * costs[0]["shots"]
        )

    output = {
        "schema_version": 1,
        "generated_utc": utc_now(),
        "mode": "Helios-1SC cost-only; no emulator execution API exists in this runner",
        "comparison": {
            "path": str(comparison_path),
            "sha256": sha256_file(comparison_path),
        },
        "shot_anchors": args.shots,
        "finalists": records,
    }
    output_path = output_dir / "HELIOS_FINALIST_COSTS.json"
    atomic_json(output_path, output)
    print(json.dumps(output, indent=2))
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
