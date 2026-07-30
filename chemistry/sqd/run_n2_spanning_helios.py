"""Fail-closed Helios validation for the frozen 16-qubit N2 spanning ansatz.

This is deliberately separate from the generic Helios smoke scripts.  It binds
one exact reduced Hamiltonian to one tournament winner, records immutable
fingerprints, asks the Helios-1SC costing service for a prediction, and only then
allows a small Helios-1E statevector job.

Run from the pinned Nexus environment (never the block2 environment):

    .venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
      --analysis-dir /path/to/retained_mps_analysis --stage prepare

    .venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
      --analysis-dir /path/to/retained_mps_analysis --stage cost \
      --shots 10

    .venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
      --analysis-dir /path/to/retained_mps_analysis --stage ideal \
      --shots 10 --max-total-cost 100

Use ``--stage noisy`` only after the ideal smoke has completed successfully.
Every stage is resumable; the manifest and raw samples are replaced atomically.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "reduced"))
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))

from lucj import build_lucj, spanning_pairs
from lucj_to_guppy import _guppy_lines_from_qiskit, lucj_qiskit_circuit
from run_reduced import postselect_energy
from sqd_recovery import score_recovery


EXPECTED_CIRCUIT_SHA256 = (
    "bad07434a60e3feefcffb4e6476a2ed64ea436da5d6b8400c72aaa282da8a04e"
)
EXPECTED_SYSTEM_SHA256 = (
    "c69163f118534117291b20edb8330348bd44a6b6a95b71ce43e90b03e678adfc"
)
PROJECT_NAME = "mettleq-n2-spanning-helios"
FROZEN_NAME = "n2_16q_spanning_frozen.npz"
MANIFEST_NAME = "HELIOS_16Q_MANIFEST.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_replication_id(replication_id: str | None) -> None:
    if replication_id and not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", replication_id
    ):
        raise ValueError(
            "--replication-id must be 1-64 safe label characters and start "
            "with a letter or digit"
        )


def replication_stage_key(
    mode: str, shots: int, replication_id: str | None
) -> str:
    validate_replication_id(replication_id)
    suffix = f"__rep_{replication_id}" if replication_id else ""
    return f"{mode}_{shots}{suffix}"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_npz(path: Path, **arrays: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.stem}.", suffix=".npz", dir=path.parent
    )
    os.close(fd)
    try:
        np.savez_compressed(tmp_name, **arrays)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    if hasattr(value, "id"):
        return {"id": str(value.id), "repr": repr(value)}
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return repr(value)


def circuit_fingerprint(circuit: Any) -> str:
    rows = []
    for instruction in circuit.data:
        rows.append(
            (
                instruction.operation.name,
                [circuit.find_bit(q).index for q in instruction.qubits],
                [float(value) for value in instruction.operation.params],
            )
        )
    return hashlib.sha256(
        json.dumps(rows, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def load_system(path: Path) -> dict[str, Any]:
    with np.load(path, allow_pickle=False) as archive:
        required = {
            "h1e",
            "eri",
            "t1",
            "t2",
            "ecore",
            "norb",
            "nelec",
            "e_fci",
            "e_hf",
        }
        missing = sorted(required.difference(archive.files))
        if missing:
            raise RuntimeError(f"{path} is missing required arrays: {missing}")
        system = {key: archive[key] for key in required}
    system["norb"] = int(system["norb"])
    system["nelec"] = tuple(map(int, np.asarray(system["nelec"]).tolist()))
    system["ecore"] = float(system["ecore"])
    system["e_fci"] = float(system["e_fci"])
    system["e_hf"] = float(system["e_hf"])
    if system["norb"] != 8 or system["nelec"] != (4, 4):
        raise RuntimeError(
            "Refusing non-certified system: expected CAS(8e,8o), "
            f"found CAS({sum(system['nelec'])}e,{system['norb']}o)"
        )
    return system


def verify_tournament(path: Path, expected_hash: str) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = [
        row
        for row in payload.get("all_evaluations", [])
        if row.get("size") == "16q" and row.get("variant") == "Spanning-Ansatz"
    ]
    if not rows:
        raise RuntimeError(f"No 16q Spanning-Ansatz rows in {path}")
    observed = {row.get("circuit_sha256") for row in rows}
    if observed != {expected_hash}:
        raise RuntimeError(
            "Tournament circuit provenance mismatch: "
            f"expected only {expected_hash}, found {sorted(observed)}"
        )
    winner = payload.get("winner", {})
    if winner.get("size") != "16q" or winner.get("variant") != "Spanning-Ansatz":
        raise RuntimeError("Tournament does not identify the 16q spanning ansatz as winner")
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "generated_utc": payload.get("generated_utc"),
        "winner": winner,
        "matching_evaluations": len(rows),
    }


def freeze_or_load_operator(
    system: dict[str, Any],
    frozen_path: Path,
    expected_circuit_hash: str,
    *,
    spanning_reps: int = 2,
    spanning_maxiter: int = 100,
) -> tuple[Any, Any, dict[str, Any]]:
    import ffsim

    pairs = spanning_pairs(system["t1"], system["t2"], system["norb"])
    if frozen_path.exists():
        with np.load(frozen_path, allow_pickle=False) as archive:
            final_rotation = archive["final_orbital_rotation"]
            if final_rotation.size == 0:
                final_rotation = None
            operator = ffsim.UCJOpSpinBalanced(
                diag_coulomb_mats=archive["diag_coulomb_mats"],
                orbital_rotations=archive["orbital_rotations"],
                final_orbital_rotation=final_rotation,
            )
        source = "loaded"
    else:
        operator, _ = build_lucj(
            system["t1"],
            system["t2"],
            system["norb"],
            n_reps=spanning_reps,
            interaction_pairs=pairs,
            optimize=True,
            optimize_options={"maxiter": spanning_maxiter},
        )
        final_rotation = operator.final_orbital_rotation
        if final_rotation is None:
            final_rotation = np.empty((0,), dtype=float)
        atomic_npz(
            frozen_path,
            diag_coulomb_mats=np.asarray(operator.diag_coulomb_mats),
            orbital_rotations=np.asarray(operator.orbital_rotations),
            final_orbital_rotation=np.asarray(final_rotation),
        )
        source = "reconstructed-and-frozen"

    circuit = lucj_qiskit_circuit(
        operator, system["norb"], system["nelec"]
    )
    observed_hash = circuit_fingerprint(circuit)
    if observed_hash != expected_circuit_hash:
        if source == "reconstructed-and-frozen":
            frozen_path.unlink(missing_ok=True)
        raise RuntimeError(
            "Frozen circuit fingerprint mismatch; no Nexus action was taken. "
            f"Expected {expected_circuit_hash}, observed {observed_hash}."
        )
    metadata = {
        "path": str(frozen_path),
        "sha256": sha256_file(frozen_path),
        "source": source,
        "circuit_sha256": observed_hash,
        "n_reps": int(operator.n_reps),
        "same_spin_pairs": [list(pair) for pair in pairs[0]],
        "opposite_spin_pairs": [list(pair) for pair in pairs[1]],
    }
    return operator, circuit, metadata


def validate_guppy_angle_encoding(
    circuit: Any, norb: int, nelec: tuple[int, int]
) -> dict[str, float | str]:
    """Prove the emitted half-turn values reproduce the Qiskit state locally."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Statevector

    roundtrip = QuantumCircuit(circuit.num_qubits)
    for instruction in circuit.data:
        name = instruction.operation.name
        qubits = [circuit.find_bit(q).index for q in instruction.qubits]
        params = instruction.operation.params
        if name in {"rz", "ry", "rx"}:
            emitted = float(f"{float(params[0]) / np.pi:.15g}")
            getattr(roundtrip, name)(emitted * np.pi, qubits[0])
        elif name in {"x", "h"}:
            getattr(roundtrip, name)(qubits[0])
        elif name == "cx":
            roundtrip.cx(qubits[0], qubits[1])
        elif name not in {"barrier", "measure"}:
            raise ValueError(f"unsupported local round-trip gate {name}")

    target = Statevector.from_instruction(circuit).data
    encoded = Statevector.from_instruction(roundtrip).data
    fidelity = float(abs(np.vdot(target, encoded)) ** 2)
    probabilities = np.abs(encoded) ** 2
    indices = np.arange(len(probabilities), dtype=np.uint64)
    n_alpha = sum((indices >> bit) & 1 for bit in range(norb))
    n_beta = sum((indices >> bit) & 1 for bit in range(norb, 2 * norb))
    valid = (n_alpha == nelec[0]) & (n_beta == nelec[1])
    sector_leakage = float(probabilities[~valid].sum())
    if fidelity < 1.0 - 1e-12 or sector_leakage > 1e-12:
        raise RuntimeError(
            "Local Guppy angle-encoding validation failed before Nexus action: "
            f"fidelity={fidelity:.16g}, sector_leakage={sector_leakage:.3e}"
        )
    return {
        "qiskit_to_guppy_state_fidelity": fidelity,
        "particle_sector_leakage_probability": sector_leakage,
        "angle_encoding": "guppy_halfturns = qiskit_radians / pi",
    }


def build_hugr(circuit: Any, source_path: Path) -> tuple[Any, dict[str, Any]]:
    source, n_qubits = _guppy_lines_from_qiskit(circuit)
    source_path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "_n2_16q_frozen_guppy", source_path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import generated Guppy source {source_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    package = module.main.compile()

    package_bytes = None
    serialization = None
    for name in ("to_bytes", "serialize", "to_json"):
        method = getattr(package, name, None)
        if callable(method):
            candidate = method()
            if isinstance(candidate, str):
                candidate = candidate.encode("utf-8")
            if isinstance(candidate, (bytes, bytearray)):
                package_bytes = bytes(candidate)
                serialization = name
                break
    if package_bytes is None:
        package_bytes = repr(package).encode("utf-8")
        serialization = "repr-fallback"

    return package, {
        "source_path": str(source_path),
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "package_sha256": hashlib.sha256(package_bytes).hexdigest(),
        "package_hash_serialization": serialization,
        "n_qubits": n_qubits,
        "angle_encoding": "guppy_halfturns = qiskit_radians / pi",
    }


def qsys_shots(result: Any, n_qubits: int) -> np.ndarray:
    rows = []
    tags = [f"q{i:02d}" for i in range(n_qubits)]
    for shot in getattr(result, "results", result):
        entries = dict(shot.entries)
        rows.append([int(entries[tag]) for tag in tags])
    return np.asarray(rows, dtype=np.uint8)


def valid_sector_pct(shots: np.ndarray, norb: int, nelec: tuple[int, int]) -> float:
    if not len(shots):
        return 0.0
    valid = (shots[:, :norb].sum(axis=1) == nelec[0]) & (
        shots[:, norb:].sum(axis=1) == nelec[1]
    )
    return 100.0 * float(np.mean(valid))


def determinant_subspace_metrics(
    shots: np.ndarray, norb: int, nelec: tuple[int, int]
) -> dict[str, int]:
    """Report solve_fermion's Cartesian alpha/beta subspace convention."""
    if not len(shots):
        return {
            "n_valid_joint_bitstrings": 0,
            "n_unique_valid_joint_bitstrings": 0,
            "n_unique_alpha": 0,
            "n_unique_beta": 0,
            "cartesian_subspace_dimension": 0,
        }
    mask = (shots[:, :norb].sum(axis=1) == nelec[0]) & (
        shots[:, norb:].sum(axis=1) == nelec[1]
    )
    valid = shots[mask]
    n_alpha = len(np.unique(valid[:, :norb], axis=0)) if len(valid) else 0
    n_beta = len(np.unique(valid[:, norb:], axis=0)) if len(valid) else 0
    n_joint = len(np.unique(valid, axis=0)) if len(valid) else 0
    return {
        "n_valid_joint_bitstrings": int(len(valid)),
        "n_unique_valid_joint_bitstrings": int(n_joint),
        "n_unique_alpha": int(n_alpha),
        "n_unique_beta": int(n_beta),
        "cartesian_subspace_dimension": int(n_alpha * n_beta),
    }


def sqd_postprocessing(shots: np.ndarray, system: dict[str, Any], n_iter: int) -> dict:
    """Apply the same declared postselection and S-CORE paths used locally."""
    valid_mask = (
        shots[:, : system["norb"]].sum(axis=1) == system["nelec"][0]
    ) & (
        shots[:, system["norb"] :].sum(axis=1) == system["nelec"][1]
    )
    postselection = None
    if np.any(valid_mask):
        post_energy, valid_pct = postselect_energy(shots, system)
        postselection = {
            "energy_Ha": float(post_energy),
            "error_mHa": float((post_energy - system["e_fci"]) * 1000.0),
            "valid_sector_pct": float(valid_pct),
        }
    score_energy, history, recovered = score_recovery(
        shots,
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        ecore=system["ecore"],
        n_iter=n_iter,
        seed=0,
    )
    return {
        "postselection": postselection,
        "score": {
            "energy_Ha": float(score_energy),
            "error_mHa": float((score_energy - system["e_fci"]) * 1000.0),
            "history_Ha": history,
            "iterations": n_iter,
            "recovered_configurations": int(recovered),
        },
    }


def version_manifest() -> dict[str, str]:
    names = [
        "qnexus",
        "quantinuum-schemas",
        "guppylang",
        "guppylang-internals",
        "hugr",
        "ffsim",
        "qiskit",
        "numpy",
    ]
    return {name: importlib.metadata.version(name) for name in names}


def helios_backend_config(qnx: Any, *, ideal: bool, seed: int) -> Any:
    """Build a Helios-1E configuration accepted by the pinned Nexus schema.

    Helios-1E controls its runtime and rejects user seeds on both the simulator
    and error model because they would be ignored. ``seed`` is retained in the
    function signature so the requested local seed can still be recorded in
    provenance without falsely claiming that Helios-1E used it.
    """
    error_model = (
        qnx.models.NoErrorModel()
        if ideal
        else qnx.models.QSystemErrorModel()
    )
    emulator_config = qnx.models.HeliosEmulatorConfig(
        simulator=qnx.models.StatevectorSimulator(),
        error_model=error_model,
    )
    return qnx.models.HeliosConfig(
        system_name="Helios-1E",
        emulator_config=emulator_config,
    )


def update_manifest(path: Path, section: str, value: Any) -> dict[str, Any]:
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
    else:
        manifest = {"schema_version": 1, "created_utc": utc_now(), "stages": {}}
    manifest["updated_utc"] = utc_now()
    manifest["stages"][section] = jsonable(value)
    atomic_json(path, manifest)
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument(
        "--tournament-results",
        type=Path,
        help="Defaults to analysis-dir/tournament_results_16q_24q_28q_v2/"
        "TOURNAMENT_RESULTS.json",
    )
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument(
        "--stage",
        choices=["prepare", "cost", "ideal", "noisy"],
        default="prepare",
    )
    parser.add_argument("--shots", type=int, default=10)
    parser.add_argument(
        "--max-total-cost",
        type=float,
        default=100.0,
        help="Hard refusal threshold in HQC for this one job",
    )
    parser.add_argument(
        "--cost-margin",
        type=float,
        default=1.05,
        help="Multiplier applied to the Helios-1SC prediction for max_cost",
    )
    parser.add_argument("--min-cost-confidence", type=float, default=94.0)
    parser.add_argument("--project", default=PROJECT_NAME)
    parser.add_argument(
        "--target-region",
        choices=["default", "us", "sg"],
        default="default",
        help=(
            "Nexus execution region. The default omits target_region and lets "
            "Nexus select an entitled region; use us/sg only when access is known."
        ),
    )
    parser.add_argument("--seed", type=int, default=137)
    parser.add_argument(
        "--replication-id",
        help=(
            "Explicit independent-execution label (letters, digits, dot, "
            "underscore or hyphen). It namespaces the manifest stage, raw "
            "sample and Nexus job name without weakening duplicate guards."
        ),
    )
    parser.add_argument(
        "--score-iters",
        type=int,
        default=1,
        help="Frozen S-CORE iteration count; campaign policy is one",
    )
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--expected-circuit-sha256", default=EXPECTED_CIRCUIT_SHA256)
    parser.add_argument("--expected-system-sha256", default=EXPECTED_SYSTEM_SHA256)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.shots < 1:
        raise ValueError("--shots must be positive")
    if args.cost_margin < 1.0:
        raise ValueError("--cost-margin must be at least 1")
    if args.score_iters != 1:
        raise ValueError(
            "--score-iters is frozen at 1 for this campaign; use a separate "
            "diagnostic output instead of changing the validation policy"
        )
    validate_replication_id(args.replication_id)

    analysis_dir = args.analysis_dir.expanduser().resolve()
    system_path = analysis_dir / "n2_16q.npz"
    system_hash = sha256_file(system_path)
    if system_hash != args.expected_system_sha256.lower():
        raise RuntimeError(
            "Exact Hamiltonian hash mismatch; no Nexus action was taken. "
            f"Expected {args.expected_system_sha256.lower()}, observed {system_hash}."
        )
    system = load_system(system_path)
    tournament_path = (
        args.tournament_results.expanduser().resolve()
        if args.tournament_results
        else analysis_dir
        / "tournament_results_16q_24q_28q_v2"
        / "TOURNAMENT_RESULTS.json"
    )
    tournament = verify_tournament(tournament_path, args.expected_circuit_sha256)

    out_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else analysis_dir / "helios_16q_spanning"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / MANIFEST_NAME
    frozen_path = out_dir / FROZEN_NAME

    operator, circuit, frozen = freeze_or_load_operator(
        system, frozen_path, args.expected_circuit_sha256
    )
    emitter_validation = validate_guppy_angle_encoding(
        circuit, system["norb"], system["nelec"]
    )
    source_path = out_dir / "n2_16q_spanning_frozen_guppy.py"
    hugr_package, hugr = build_hugr(circuit, source_path)
    n_two_qubit = sum(
        instruction.operation.num_qubits == 2 for instruction in circuit.data
    )
    prepare_record = {
        "completed_utc": utc_now(),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "packages": version_manifest(),
        },
        "hamiltonian": {
            "path": str(system_path),
            "sha256": system_hash,
            "basis": "active-RHF orbitals from the exact tracker FCIDUMP",
            "norb": system["norb"],
            "nelec": list(system["nelec"]),
            "e_fci": system["e_fci"],
            "ecore": system["ecore"],
        },
        "tournament": tournament,
        "frozen_operator": frozen,
        "qiskit_circuit": {
            "sha256": circuit_fingerprint(circuit),
            "n_qubits": circuit.num_qubits,
            "two_qubit_gates_prefusion": n_two_qubit,
        },
        "hugr": hugr,
        "emitter_validation": emitter_validation,
    }
    update_manifest(manifest_path, "prepare", prepare_record)
    print(json.dumps(prepare_record, indent=2))
    if args.stage == "prepare":
        return

    import qnexus as qnx

    # Validate the exact target configuration before any upload or remote call.
    # The cost-only stage intentionally does not need an emulator configuration.
    requested_backend_config = None
    if args.stage in {"ideal", "noisy"}:
        requested_backend_config = helios_backend_config(
            qnx, ideal=args.stage == "ideal", seed=args.seed
        )

    try:
        project = qnx.projects.get_or_create(name=args.project)
    except Exception as exc:
        error_record = {
            "failed_utc": utc_now(),
            "requested_stage": args.stage,
            "exception_type": type(exc).__name__,
            "message": str(exc),
            "remote_action_completed": False,
            "recovery": (
                "Run `.venv-qtm/bin/qnx login` in an interactive WSL terminal, "
                "then repeat the same command."
            ),
        }
        update_manifest(manifest_path, "nexus_connection_error", error_record)
        raise RuntimeError(
            "Nexus authentication/preflight failed before HUGR upload; "
            "no remote job was submitted. "
            f"{error_record['recovery']}"
        ) from exc
    qnx.context.set_active_project(project)
    upload_ref = qnx.hugr.upload(
        hugr_package,
        name=f"n2-16q-spanning-{hugr['source_sha256'][:12]}",
        project=project,
    )
    upload_record = {
        "completed_utc": utc_now(),
        "project": jsonable(project),
        "hugr_ref": jsonable(upload_ref),
        "source_sha256": hugr["source_sha256"],
        "package_sha256": hugr["package_sha256"],
    }
    update_manifest(manifest_path, "upload", upload_record)

    cost_confidence = qnx.hugr.cost_confidence(
        programs=[upload_ref],
        n_shots=[args.shots],
        project=project,
        system_name="Helios-1",
    )
    prediction, confidence = map(float, cost_confidence[0])
    max_cost = prediction * args.cost_margin
    cost_record = {
        "completed_utc": utc_now(),
        "syntax_checker": "Helios-1SC",
        "costing_system_name": "Helios-1",
        "shots": args.shots,
        "predicted_hqc": prediction,
        "confidence": confidence,
        "cost_margin": args.cost_margin,
        "proposed_max_cost_hqc": max_cost,
        "hard_job_limit_hqc": args.max_total_cost,
        "passed": (
            confidence >= args.min_cost_confidence
            and max_cost <= args.max_total_cost
        ),
    }
    update_manifest(manifest_path, f"cost_{args.shots}", cost_record)
    print(json.dumps(cost_record, indent=2))
    if args.stage == "cost":
        return
    if not cost_record["passed"]:
        raise RuntimeError(
            "Helios-1SC cost gate failed; Helios-1E was not submitted. "
            f"confidence={confidence:.2f}, proposed max_cost={max_cost:.3f} HQC"
        )

    is_ideal = args.stage == "ideal"
    replication_suffix = (
        f"__rep_{args.replication_id}" if args.replication_id else ""
    )
    stage_key = replication_stage_key(
        "ideal" if is_ideal else "noisy", args.shots, args.replication_id
    )
    current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    previous_stage = current_manifest.get("stages", {}).get(stage_key)
    protected_status = previous_stage and previous_stage.get("status") in {
        "submitted",
        "completed",
    }
    ambiguous_submission = (
        previous_stage
        and previous_stage.get("status") == "submitting"
        and previous_stage.get("job_ref") is not None
    )
    if protected_status or ambiguous_submission:
        raise RuntimeError(
            f"{stage_key} is already {previous_stage['status']}; refusing a "
            "duplicate Helios-1E submission."
        )
    attempt_number = 1
    if previous_stage:
        attempt_number = int(previous_stage.get("attempt", 1)) + 1
        archive_key = f"{stage_key}_attempt_{attempt_number - 1}"
        archive_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if archive_key in archive_manifest.get("stages", {}):
            raise RuntimeError(
                f"Cannot archive {stage_key}: {archive_key} already exists"
            )
        update_manifest(manifest_path, archive_key, previous_stage)
    if not is_ideal:
        required_ideal_key = replication_stage_key(
            "ideal", args.shots, args.replication_id
        )
        required_ideal = current_manifest.get("stages", {}).get(required_ideal_key)
        if not (
            required_ideal
            and required_ideal.get("status") == "completed"
            and required_ideal.get("valid_sector_pct") == 100.0
            and required_ideal.get("observed_shots")
            == required_ideal.get("shots")
        ):
            raise RuntimeError(
                f"No completed 100%-valid matched ideal stage "
                f"{required_ideal_key!r} is recorded; refusing the noisy "
                "submission."
            )
    backend_config = requested_backend_config
    if backend_config is None:
        raise RuntimeError("Internal error: missing prevalidated Helios-1E config")
    label = "ideal" if is_ideal else "noisy"
    submission = {
        "submitted_utc": utc_now(),
        "target": "Helios-1E",
        "mode": label,
        "shots": args.shots,
        "n_qubits": 16,
        "max_cost_hqc": max_cost,
        "requested_seed": args.seed,
        "seed_applied": False,
        "seed_note": "Helios-1E rejects simulator/error-model seeds because they are ignored.",
        "target_region": (
            "Nexus account default"
            if args.target_region == "default"
            else args.target_region
        ),
        "backend_config": jsonable(backend_config),
        "status": "submitting",
        "attempt": attempt_number,
        "replication_id": args.replication_id or "primary",
        "emitter_source_sha256": hugr["source_sha256"],
        "emitter_package_sha256": hugr["package_sha256"],
        "emitter_validation": emitter_validation,
    }
    if previous_stage and previous_stage.get("status") == "submitting":
        submission["retry_of_uncreated_submission"] = {
            "submitted_utc": previous_stage.get("submitted_utc"),
            "reason": "prior attempt has no job_ref and therefore created no job",
        }
    update_manifest(manifest_path, stage_key, submission)

    replication_job_suffix = (
        f"-rep-{args.replication_id}" if args.replication_id else ""
    )
    execute_kwargs = dict(
        programs=[upload_ref],
        n_shots=[args.shots],
        n_qubits=[16],
        max_cost=[max_cost],
        backend_config=backend_config,
        name=(
            f"n2-16q-spanning-{label}-{args.shots}{replication_job_suffix}-"
            f"{datetime.now():%Y%m%d-%H%M%S}"
        ),
        description=(
            "Frozen N2 CAS(8e,8o) spanning-ansatz validation. "
            f"circuit_sha256={args.expected_circuit_sha256}; "
            f"replication_id={args.replication_id or 'primary'}"
        ),
        project=project,
    )
    if args.target_region != "default":
        execute_kwargs["target_region"] = args.target_region
    try:
        job_ref = qnx.start_execute_job(**execute_kwargs)
    except Exception as exc:
        submission.update(
            {
                "failed_utc": utc_now(),
                "status": "submission-failed",
                "remote_action_completed": False,
                "exception_type": type(exc).__name__,
                "message": str(exc),
            }
        )
        update_manifest(manifest_path, stage_key, submission)
        raise RuntimeError(
            "Helios-1E job creation failed; no job_ref was returned and the "
            "stage is safe to retry after correcting the reported cause."
        ) from exc
    submission["job_ref"] = jsonable(job_ref)
    submission["status"] = "submitted"
    update_manifest(manifest_path, stage_key, submission)
    print(json.dumps(submission, indent=2))
    if not args.wait:
        print("Job submitted. Re-run with --wait only when submitting a new job is intended.")
        return

    qnx.jobs.wait_for(job_ref)
    result_refs = qnx.jobs.results(job_ref)
    result = result_refs[0].download_result()
    shots = qsys_shots(result, 16)
    raw_path = out_dir / (
        f"helios_1e_{label}_{args.shots}{replication_suffix}_"
        f"attempt_{attempt_number}_shots.npz"
    )
    atomic_npz(raw_path, shots=shots)
    completed = {
        **submission,
        "completed_utc": utc_now(),
        "status": "completed",
        "result_refs": jsonable(result_refs),
        "observed_shots": int(len(shots)),
        "valid_sector_pct": valid_sector_pct(
            shots, system["norb"], system["nelec"]
        ),
        "determinant_subspace": determinant_subspace_metrics(
            shots, system["norb"], system["nelec"]
        ),
        "raw_samples": {
            "path": str(raw_path),
            "sha256": sha256_file(raw_path),
        },
        "sqd": sqd_postprocessing(shots, system, args.score_iters),
    }
    if is_ideal and (
        len(shots) != args.shots or completed["valid_sector_pct"] != 100.0
    ):
        completed["status"] = "failed-ideal-validation"
    update_manifest(manifest_path, stage_key, completed)
    print(json.dumps(completed, indent=2))
    if completed["status"] != "completed":
        raise RuntimeError(
            "Ideal Helios-1E result failed particle-sector/shot-count validation; "
            "do not submit the noisy stage."
        )


if __name__ == "__main__":
    main()
