"""Build a controller-ready N2 experiment table without training a controller.

Every row carries immutable source provenance plus chemistry and sample-stream
group keys.  Outcome columns are explicitly excluded from the feature allowlist.
Nested shot prefixes, recovery-grid evaluations, and repeat views of the same
sample stream must remain in one split group to prevent leakage.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FEATURE_COLUMNS = [
    "geometry_angstrom",
    "basis_variant",
    "active_space",
    "qubits",
    "n_spatial_orbitals",
    "candidate_family",
    "variant",
    "repetitions",
    "two_qubit_gates",
    "shots",
    "noise_model",
    "noise_probability",
    "recovery_initialization",
    "recovery_iterations",
    "recovery_cap",
    "backend",
    "emulator_mode",
]
LABEL_COLUMNS = [
    "label_energy_Ha",
    "label_error_mHa",
    "label_postselection_error_mHa",
    "label_valid_sector_pct",
    "label_unique_joint",
    "label_cartesian_dimension",
    "label_recovered_joint",
    "label_runtime_seconds",
    "label_cost_hqc",
]
PROHIBITED_FEATURE_COLUMNS = LABEL_COLUMNS + [
    "status",
    "job_id",
    "outcome_available",
]
CORE_TRAINING_FEATURES = [
    "geometry_angstrom",
    "active_space",
    "candidate_family",
    "shots",
]
TRAINING_EXCLUSION_FLAGS = {
    "legacy_best_of_postselection_and_score_label",
    "duplicates_underlying_scaling_stream",
    "validation_seed",
    "smoke_test_only",
}
RECORD_COLUMNS = [
    "record_id",
    "record_type",
    "source_name",
    "source_path",
    "source_sha256",
    "source_row_index",
    "status",
    "geometry_angstrom",
    "basis_variant",
    "system_sha256",
    "active_space",
    "qubits",
    "n_spatial_orbitals",
    "n_alpha",
    "n_beta",
    "candidate_family",
    "variant",
    "repetitions",
    "circuit_sha256",
    "two_qubit_gates",
    "sampling_seed",
    "sample_sha256",
    "shots",
    "noise_model",
    "noise_probability",
    "recovery_initialization",
    "recovery_iterations",
    "recovery_cap",
    "recovery_seed",
    "backend",
    "emulator_mode",
    "job_id",
    "feature_gate_shot_proxy",
    *LABEL_COLUMNS,
    "reference_energy_Ha",
    "reference_kind",
    "chemistry_group_key",
    "sample_group_key",
    "split_group_key",
    "recommended_split",
    "outcome_available",
    "usable_for_controller_training",
    "missing_features",
    "missing_labels",
    "quality_flags",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tournament", type=Path)
    parser.add_argument("--matched-reps", type=Path)
    parser.add_argument("--recovery-policy", type=Path)
    parser.add_argument("--helios-manifest", type=Path)
    parser.add_argument("--mps-baseline", type=Path)
    parser.add_argument("--geometry-manifest", type=Path)
    parser.add_argument("--geometry-pilot", type=Path)
    parser.add_argument("--classical-baselines", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--csv-output", type=Path)
    return parser.parse_args()


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def stable_hash(value: Any, length: int | None = None) -> str:
    digest = hashlib.sha256(canonical(value).encode()).hexdigest()
    return digest[:length] if length else digest


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_source(name: str, path: Path | None) -> tuple[dict | None, dict]:
    if path is None:
        return None, {"name": name, "status": "not_supplied"}
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        return None, {
            "name": name,
            "status": "missing",
            "path": str(resolved),
        }
    digest = sha256_file(resolved)
    return json.loads(resolved.read_text(encoding="utf-8")), {
        "name": name,
        "status": "loaded",
        "path": str(resolved),
        "sha256": digest,
    }


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=RECORD_COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        key: (
                            canonical(row[key])
                            if isinstance(row.get(key), (list, dict))
                            else row.get(key)
                        )
                        for key in RECORD_COLUMNS
                    }
                )
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def freeze_source_snapshots(sources: list[dict], output_dir: Path) -> None:
    snapshot_dir = output_dir / "source_snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    for source in sources:
        if source.get("status") != "loaded":
            continue
        original = Path(source["path"])
        content = original.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest != source["sha256"]:
            raise RuntimeError(f"source changed during assembly: {original}")
        snapshot = snapshot_dir / f"{source['name']}_{digest[:16]}.json"
        if snapshot.exists():
            if hashlib.sha256(snapshot.read_bytes()).hexdigest() != digest:
                raise RuntimeError(f"immutable source snapshot mismatch: {snapshot}")
        else:
            descriptor, temporary = tempfile.mkstemp(
                prefix=f".{snapshot.name}.", suffix=".tmp", dir=snapshot_dir
            )
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, snapshot)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
        source["snapshot_path"] = str(snapshot)
        source["snapshot_sha256"] = digest


def qbits(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value).lower().removesuffix("q")
    return int(text) if text.isdigit() else None


def source_fields(source: dict) -> dict:
    return {
        "source_name": source["name"],
        "source_path": source.get("path"),
        "source_sha256": source.get("sha256"),
    }


def split_for_geometry(geometry: float | None) -> str:
    # Frozen geometry-holdout assignment. Rows sharing sample_group_key are
    # additionally forced together by split_group_key.
    if geometry == 1.1:
        return "validation"
    if geometry == 1.5:
        return "test"
    if geometry == 3.0:
        return "train"
    return "unassigned"


def finalize_record(record: dict, row_index: int) -> dict:
    normalized = {column: None for column in RECORD_COLUMNS}
    normalized.update(record)
    normalized["source_row_index"] = row_index
    geometry = normalized["geometry_angstrom"]
    chemistry_identity = {
        "geometry": geometry,
        "basis": normalized["basis_variant"],
        "system_sha256": normalized["system_sha256"],
        "active_space": normalized["active_space"],
    }
    normalized["chemistry_group_key"] = stable_hash(chemistry_identity, 20)
    if normalized["sample_sha256"]:
        # A single archive can expose raw/noisy views and multiple prefixes or
        # recovery grids. Its content hash takes precedence over row metadata.
        sample_identity = {"sample_sha256": normalized["sample_sha256"]}
    else:
        sample_identity = {
            "chemistry": normalized["chemistry_group_key"],
            "circuit_sha256": normalized["circuit_sha256"],
            "sampling_seed": normalized["sampling_seed"],
            "noise_model": normalized["noise_model"],
            "noise_probability": normalized["noise_probability"],
            "backend": normalized["backend"],
            "emulator_mode": normalized["emulator_mode"],
            "job_id": normalized["job_id"],
        }
    normalized["sample_group_key"] = stable_hash(sample_identity, 20)
    normalized["split_group_key"] = stable_hash(
        {
            "chemistry": normalized["chemistry_group_key"],
            "sample": normalized["sample_group_key"],
        },
        20,
    )
    normalized["recommended_split"] = split_for_geometry(geometry)
    if (
        normalized["two_qubit_gates"] is not None
        and normalized["shots"] is not None
    ):
        normalized["feature_gate_shot_proxy"] = (
            normalized["two_qubit_gates"] * normalized["shots"]
        )
    normalized["outcome_available"] = any(
        normalized[column] is not None for column in LABEL_COLUMNS
    )
    normalized["missing_features"] = [
        column for column in FEATURE_COLUMNS if normalized[column] is None
    ]
    normalized["missing_labels"] = [
        column for column in LABEL_COLUMNS if normalized[column] is None
    ]
    normalized["quality_flags"] = list(normalized.get("quality_flags") or [])
    excluded = TRAINING_EXCLUSION_FLAGS.intersection(
        normalized["quality_flags"]
    )
    normalized["usable_for_controller_training"] = bool(
        normalized["label_error_mHa"] is not None
        and all(normalized[column] is not None for column in CORE_TRAINING_FEATURES)
        and not excluded
        and normalized["status"] in (None, "completed", "evaluated")
    )
    record_identity = {
        key: normalized[key]
        for key in (
            "record_type",
            "source_sha256",
            "source_row_index",
            "sample_group_key",
            "shots",
            "recovery_initialization",
            "recovery_iterations",
            "recovery_cap",
            "status",
        )
    }
    normalized["record_id"] = stable_hash(record_identity, 24)
    return normalized


def add_tournament(records: list, payload: dict, source: dict) -> None:
    for index, row in enumerate(payload.get("all_evaluations", [])):
        qubits = qbits(row.get("size"))
        records.append(
            finalize_record(
                {
                    **source_fields(source),
                    "record_type": "tournament_evaluation",
                    "status": "evaluated",
                    "geometry_angstrom": 3.0,
                    "basis_variant": "canonical_frontier",
                    "active_space": row.get("size"),
                    "qubits": qubits,
                    "n_spatial_orbitals": qubits // 2 if qubits else None,
                    "candidate_family": "ansatz",
                    "variant": row.get("variant"),
                    "repetitions": row.get("n_reps"),
                    "circuit_sha256": row.get("circuit_sha256"),
                    "two_qubit_gates": row.get("two_qubit_gates"),
                    "sampling_seed": row.get("seed"),
                    "shots": row.get("shots"),
                    "noise_model": "local_independent_bitflip",
                    "noise_probability": row.get("noise"),
                    "label_energy_Ha": row.get("e_sqd"),
                    "label_error_mHa": row.get("best_err_mHa"),
                    "label_postselection_error_mHa": row.get("err_post_mHa"),
                    "label_valid_sector_pct": row.get("valid_post_pct"),
                    "label_recovered_joint": row.get("subspace_size"),
                    "reference_kind": "reduced-space FCI",
                    "quality_flags": [
                        "legacy_best_of_postselection_and_score_label",
                        "nested_shot_prefixes_grouped",
                    ],
                },
                index,
            )
        )


def add_matched_reps(records: list, payload: dict, source: dict) -> None:
    index = 0
    for pair in payload.get("matched_pairs", []):
        for reps in (2, 3):
            row = pair[f"reps{reps}"]
            qubits = qbits(row.get("size"))
            records.append(
                finalize_record(
                    {
                        **source_fields(source),
                        "record_type": "matched_repetition_evaluation",
                        "status": "evaluated",
                        "geometry_angstrom": 3.0,
                        "basis_variant": "canonical_frontier",
                        "active_space": row.get("size"),
                        "qubits": qubits,
                        "n_spatial_orbitals": qubits // 2 if qubits else None,
                        "candidate_family": "spanning_ansatz",
                        "variant": f"reps{reps}",
                        "repetitions": reps,
                        "circuit_sha256": row.get("circuit_sha256"),
                        "two_qubit_gates": row.get("two_qubit_gates"),
                        "sampling_seed": row.get("sampling_seed"),
                        "shots": row.get("shots"),
                        "noise_model": "local_independent_bitflip",
                        "noise_probability": row.get("noise"),
                        "recovery_initialization": row.get(
                            "score_initialization"
                        ),
                        "recovery_iterations": row.get(
                            "fixed_score_iteration"
                        ),
                        "recovery_cap": row.get("score_cap"),
                        "recovery_seed": row.get("recovery_seed"),
                        "label_error_mHa": row.get("score_error_mHa"),
                        "label_postselection_error_mHa": row.get(
                            "postselection_error_mHa"
                        ),
                        "label_valid_sector_pct": row.get("valid_shots_pct"),
                        "label_unique_joint": row.get("valid_unique_joint"),
                        "label_recovered_joint": row.get("recovered_joint"),
                        "reference_kind": "reduced-space FCI",
                        "quality_flags": [
                            "curated_matched_view",
                            "duplicates_underlying_scaling_stream",
                        ],
                    },
                    index,
                )
            )
            index += 1


def add_recovery(records: list, payload: dict, source: dict) -> None:
    for index, row in enumerate(payload.get("all_rows", [])):
        diagnostics = row.get("diagnostics", {})
        recovery = row.get("recovery", {})
        qubits = qbits(row.get("size"))
        records.append(
            finalize_record(
                {
                    **source_fields(source),
                    "record_type": "recovery_policy_evaluation",
                    "status": "evaluated",
                    "geometry_angstrom": 3.0,
                    "basis_variant": "canonical_frontier",
                    "active_space": row.get("size"),
                    "qubits": qubits,
                    "n_spatial_orbitals": qubits // 2 if qubits else None,
                    "candidate_family": "spanning_ansatz",
                    "variant": f"reps{row.get('reps')}",
                    "repetitions": row.get("reps"),
                    "two_qubit_gates": row.get("two_qubit_gates"),
                    "sampling_seed": row.get("sampling_seed"),
                    "sample_sha256": row.get("sample_sha256"),
                    "shots": row.get("shots"),
                    "noise_model": "local_independent_bitflip",
                    "noise_probability": 0.03,
                    "recovery_initialization": row.get("initialization"),
                    "recovery_iterations": row.get("iteration"),
                    "recovery_cap": row.get("cap"),
                    "recovery_seed": payload.get("recovery_seed"),
                    "label_energy_Ha": recovery.get("energy_Ha"),
                    "label_error_mHa": recovery.get("error_mHa"),
                    "label_postselection_error_mHa": row.get(
                        "postselection_error_mHa"
                    ),
                    "label_valid_sector_pct": diagnostics.get("valid_shots_pct"),
                    "label_unique_joint": diagnostics.get(
                        "valid_unique_joint_configurations"
                    ),
                    "label_cartesian_dimension": recovery.get(
                        "alpha_beta_cartesian_dimension"
                    ),
                    "label_recovered_joint": recovery.get("joint_determinants"),
                    "reference_kind": "reduced-space FCI",
                    "quality_flags": [
                        "recovery_grid_same_samples_grouped",
                        (
                            "validation_seed"
                            if row.get("sampling_seed")
                            in payload.get("split", {}).get(
                                "validation_sampling_seeds", []
                            )
                            else "tuning_seed"
                        ),
                    ],
                },
                index,
            )
        )


def add_helios(records: list, payload: dict, source: dict) -> None:
    prepare = payload.get("stages", {}).get("prepare", {})
    hamiltonian = prepare.get("hamiltonian", {})
    circuit = prepare.get("frozen_operator", {})
    index = 0
    for key, stage in payload.get("stages", {}).items():
        if key.startswith("cost_"):
            records.append(
                finalize_record(
                    {
                        **source_fields(source),
                        "record_type": "helios_cost_estimate",
                        "status": "completed" if stage.get("passed") else "failed",
                        "geometry_angstrom": 3.0,
                        "basis_variant": "canonical_frontier",
                        "system_sha256": hamiltonian.get("sha256"),
                        "active_space": "16q",
                        "qubits": 16,
                        "n_spatial_orbitals": 8,
                        "candidate_family": "spanning_ansatz",
                        "variant": "reps2",
                        "repetitions": 2,
                        "circuit_sha256": circuit.get("circuit_sha256"),
                        "two_qubit_gates": 672,
                        "shots": stage.get("shots"),
                        "backend": stage.get("syntax_checker"),
                        "label_cost_hqc": stage.get("predicted_hqc"),
                        "quality_flags": ["cost_estimate_not_realized_cost"],
                    },
                    index,
                )
            )
            index += 1
        elif key.startswith(("ideal_", "noisy_")):
            sqd = stage.get("sqd", {})
            score = sqd.get("score", {})
            post = sqd.get("postselection", {})
            subspace = stage.get("determinant_subspace", {})
            job_ref = stage.get("job_ref", {})
            records.append(
                finalize_record(
                    {
                        **source_fields(source),
                        "record_type": "helios_emulator_execution",
                        "status": stage.get("status"),
                        "geometry_angstrom": 3.0,
                        "basis_variant": "canonical_frontier",
                        "system_sha256": hamiltonian.get("sha256"),
                        "active_space": "16q",
                        "qubits": stage.get("n_qubits", 16),
                        "n_spatial_orbitals": 8,
                        "n_alpha": 4,
                        "n_beta": 4,
                        "candidate_family": "spanning_ansatz",
                        "variant": "reps2",
                        "repetitions": 2,
                        "circuit_sha256": circuit.get("circuit_sha256"),
                        "two_qubit_gates": 672,
                        "sampling_seed": stage.get("requested_seed"),
                        "sample_sha256": stage.get("raw_samples", {}).get("sha256"),
                        "shots": stage.get("shots"),
                        "noise_model": (
                            "none"
                            if stage.get("mode") == "ideal"
                            else "Helios_QSystemErrorModel"
                        ),
                        "recovery_iterations": score.get("iterations"),
                        "backend": stage.get("target"),
                        "emulator_mode": stage.get("mode"),
                        "job_id": job_ref.get("id"),
                        "label_energy_Ha": score.get("energy_Ha"),
                        "label_error_mHa": score.get("error_mHa"),
                        "label_postselection_error_mHa": post.get("error_mHa"),
                        "label_valid_sector_pct": stage.get("valid_sector_pct"),
                        "label_unique_joint": subspace.get(
                            "n_unique_valid_joint_bitstrings"
                        ),
                        "label_cartesian_dimension": subspace.get(
                            "cartesian_subspace_dimension"
                        ),
                        "label_recovered_joint": score.get(
                            "recovered_configurations"
                        ),
                        "reference_energy_Ha": hamiltonian.get("e_fci"),
                        "reference_kind": "reduced-space FCI",
                        "quality_flags": [
                            (
                                "smoke_test_only"
                                if int(stage.get("shots") or 0) <= 10
                                else "emulator_pilot"
                            ),
                            (
                                "corrected_emitter"
                                if stage.get("emitter_validation")
                                else "legacy_emitter_attempt"
                            ),
                        ],
                    },
                    index,
                )
            )
            index += 1


def add_mps(records: list, payload: dict, source: dict) -> None:
    reference = payload.get("comparison_reference", {})
    for index, row in enumerate(payload.get("rows", [])):
        records.append(
            finalize_record(
                {
                    **source_fields(source),
                    "record_type": "retained_mps_baseline",
                    "status": "evaluated",
                    "geometry_angstrom": 3.0,
                    "basis_variant": "canonical_full_space",
                    "system_sha256": payload.get("fcidump_sha256"),
                    "active_space": "56q_full",
                    "qubits": payload.get("n_spin_orbitals_or_qubits"),
                    "n_spatial_orbitals": payload.get("n_spatial_orbitals"),
                    "n_alpha": payload.get("nelec", [None, None])[0],
                    "n_beta": payload.get("nelec", [None, None])[1],
                    "candidate_family": "retained_dmrg_mps",
                    "variant": "SU2_to_Sz_sampling",
                    "sampling_seed": (
                        payload.get("samples_report") or {}
                    ).get("sampling_seed"),
                    "sample_sha256": payload.get("samples_sha256"),
                    "shots": row.get("samples"),
                    "noise_model": "none",
                    "label_energy_Ha": row.get("energy_Ha"),
                    "label_error_mHa": row.get(
                        "difference_vs_reference_mHa"
                    ),
                    "label_unique_joint": row.get(
                        "unique_joint_determinants"
                    ),
                    "label_cartesian_dimension": row.get(
                        "cartesian_subspace_dimension"
                    ),
                    "label_runtime_seconds": row.get(
                        "diagonalization_seconds"
                    ),
                    "reference_energy_Ha": reference.get("energy_Ha"),
                    "reference_kind": reference.get("label"),
                    "quality_flags": [
                        "nested_sample_prefixes_grouped",
                        "independent_reference_not_exact_fcidump_error",
                    ],
                },
                index,
            )
        )


def geometry_system_map(payload: dict) -> dict:
    result = {}
    for system in payload.get("systems", []):
        result[
            (
                float(system["geometry_angstrom"]),
                system.get("basis_variant"),
            )
        ] = system
    return result


def add_geometry_pilot(records: list, payload: dict, source: dict) -> None:
    systems = geometry_system_map(payload)
    frozen = payload.get("frozen_policy", {})
    for index, row in enumerate(payload.get("rows", [])):
        geometry = float(row["geometry_angstrom"])
        basis = row.get("basis_variant")
        system = systems.get((geometry, basis), {})
        circuit = row.get("circuit", {})
        diagnostics = row.get("diagnostics", {})
        score = row.get("score", {})
        post = row.get("postselection", {})
        records.append(
            finalize_record(
                {
                    **source_fields(source),
                    "record_type": "three_geometry_pilot",
                    "status": "evaluated",
                    "geometry_angstrom": geometry,
                    "basis_variant": basis,
                    "system_sha256": system.get("system_sha256"),
                    "active_space": "16q",
                    "qubits": 16,
                    "n_spatial_orbitals": 8,
                    "n_alpha": 4,
                    "n_beta": 4,
                    "candidate_family": "spanning_ansatz",
                    "variant": "frozen_16q_winner_graph",
                    "repetitions": frozen.get("n_reps"),
                    "circuit_sha256": circuit.get("sha256"),
                    "two_qubit_gates": circuit.get("two_qubit_gates"),
                    "sampling_seed": row.get("sampling_seed"),
                    "sample_sha256": (
                        row.get("sample_path", {}).get("sha256")
                        if isinstance(row.get("sample_path"), dict)
                        else stable_hash(row.get("sample_path"))
                    ),
                    "shots": row.get("shots"),
                    "noise_model": row.get("noise_model"),
                    "noise_probability": row.get("noise_probability"),
                    "recovery_initialization": frozen.get(
                        "recovery_initialization"
                    ),
                    "recovery_iterations": frozen.get("recovery_iterations"),
                    "recovery_cap": frozen.get("recovery_cap"),
                    "recovery_seed": frozen.get("recovery_seed"),
                    "label_energy_Ha": score.get("energy_Ha"),
                    "label_error_mHa": score.get("error_mHa"),
                    "label_postselection_error_mHa": post.get("error_mHa"),
                    "label_valid_sector_pct": diagnostics.get(
                        "valid_shots_pct"
                    ),
                    "label_unique_joint": diagnostics.get(
                        "valid_unique_joint_configurations"
                    ),
                    "label_cartesian_dimension": score.get(
                        "alpha_beta_cartesian_dimension"
                    ),
                    "label_recovered_joint": score.get("joint_determinants"),
                    "reference_energy_Ha": system.get("reference", {}).get("e_fci"),
                    "reference_kind": "geometry-specific reduced-space FCI",
                    "quality_flags": [
                        "local_bitflip_proxy_not_helios",
                        "nested_shot_prefixes_grouped",
                    ],
                },
                index,
            )
        )


def add_geometry_inputs(records: list, payload: dict, source: dict) -> None:
    index = 0
    for geometry_key, point in payload.get("geometries", {}).items():
        for basis, variant in point.get("basis_variants", {}).items():
            for active_space, space in variant.get("spaces", {}).items():
                records.append(
                    finalize_record(
                        {
                            **source_fields(source),
                            "record_type": "geometry_input",
                            "status": variant.get("status"),
                            "geometry_angstrom": float(geometry_key),
                            "basis_variant": basis,
                            "system_sha256": space.get("artifact_sha256"),
                            "active_space": active_space,
                            "qubits": space.get("qubits"),
                            "n_spatial_orbitals": space.get("norb"),
                            "n_alpha": space.get("nelec", [None, None])[0],
                            "n_beta": space.get("nelec", [None, None])[1],
                            "candidate_family": "input_only",
                            "reference_kind": "no outcome yet",
                            "quality_flags": ["missing_experimental_outcome"],
                        },
                        index,
                    )
                )
                index += 1


def add_classical_baselines(records: list, payload: dict, source: dict) -> None:
    for index, row in enumerate(payload.get("rows", [])):
        records.append(
            finalize_record(
                {
                    **source_fields(source),
                    "record_type": "classical_subspace_baseline",
                    "status": "evaluated",
                    "geometry_angstrom": 3.0,
                    "basis_variant": "canonical_frontier",
                    "system_sha256": payload.get("system_sha256"),
                    "active_space": "16q",
                    "qubits": 16,
                    "n_spatial_orbitals": payload.get("norb"),
                    "n_alpha": payload.get("nelec", [None, None])[0],
                    "n_beta": payload.get("nelec", [None, None])[1],
                    "candidate_family": "classical_subspace",
                    "variant": row.get("method"),
                    "sampling_seed": row.get("seed"),
                    "shots": row.get("target_subspace_dimension"),
                    "noise_model": "none",
                    "label_energy_Ha": row.get("energy"),
                    "label_error_mHa": row.get("error_mHa"),
                    "label_cartesian_dimension": row.get(
                        "actual_subspace_dimension"
                    ),
                    "reference_energy_Ha": payload.get("e_fci"),
                    "reference_kind": "reduced-space FCI",
                    "quality_flags": ["classical_comparator_not_quantum_action"],
                },
                index,
            )
        )


def main() -> None:
    args = parse_args()
    specifications = [
        ("tournament", args.tournament, add_tournament),
        ("matched_reps", args.matched_reps, add_matched_reps),
        ("recovery_policy", args.recovery_policy, add_recovery),
        ("helios_manifest", args.helios_manifest, add_helios),
        ("mps_baseline", args.mps_baseline, add_mps),
        ("geometry_manifest", args.geometry_manifest, add_geometry_inputs),
        ("geometry_pilot", args.geometry_pilot, add_geometry_pilot),
        ("classical_baselines", args.classical_baselines, add_classical_baselines),
    ]
    records = []
    sources = []
    for name, path, loader in specifications:
        payload, source = load_source(name, path)
        sources.append(source)
        if payload is not None:
            loader(records, payload, source)

    ids = [row["record_id"] for row in records]
    if len(ids) != len(set(ids)):
        duplicates = [key for key, count in Counter(ids).items() if count > 1]
        raise RuntimeError(f"record_id collision or duplicate rows: {duplicates[:5]}")

    counts = Counter(row["record_type"] for row in records)
    split_counts = Counter(row["recommended_split"] for row in records)
    usable = [row for row in records if row["usable_for_controller_training"]]
    completed_helios_modes = {
        row["emulator_mode"]
        for row in records
        if row["record_type"] == "helios_emulator_execution"
        and row["status"] == "completed"
    }
    completed_noisy_pilots = [
        row
        for row in records
        if row["record_type"] == "helios_emulator_execution"
        and row["emulator_mode"] == "noisy"
        and row["status"] == "completed"
        and int(row["shots"] or 0) >= 500
    ]
    geometry_outcomes = {
        row["geometry_angstrom"]
        for row in records
        if row["record_type"] == "three_geometry_pilot"
        and row["label_error_mHa"] is not None
    }
    gates = {
        "tournament_loaded": counts["tournament_evaluation"] > 0,
        "matched_repetition_comparison_loaded": (
            counts["matched_repetition_evaluation"] > 0
        ),
        "recovery_policy_loaded": counts["recovery_policy_evaluation"] > 0,
        "retained_mps_baseline_loaded": counts["retained_mps_baseline"] >= 6,
        "three_geometry_outcomes_loaded": geometry_outcomes >= {1.1, 1.5, 3.0},
        "helios_ideal_completed": "ideal" in completed_helios_modes,
        "helios_noisy_completed": "noisy" in completed_helios_modes,
        "helios_noisy_replication_or_shot_curve": (
            len(completed_noisy_pilots) >= 3
            or len({row["shots"] for row in completed_noisy_pilots}) >= 2
        ),
        "minimum_usable_rows": len(usable) >= 100,
    }
    design_gate_names = {
        "tournament_loaded",
        "matched_repetition_comparison_loaded",
        "recovery_policy_loaded",
        "retained_mps_baseline_loaded",
        "three_geometry_outcomes_loaded",
        "helios_ideal_completed",
        "helios_noisy_completed",
        "minimum_usable_rows",
    }
    leakage_warnings = [
        {
            "code": "nested_prefix_leakage",
            "severity": "critical",
            "rule": (
                "All shot/sample prefixes from one underlying stream must remain "
                "in the same split_group_key."
            ),
        },
        {
            "code": "recovery_grid_leakage",
            "severity": "critical",
            "rule": (
                "Recovery policies evaluated on the same sample_sha256 must not "
                "cross train/validation/test boundaries."
            ),
        },
        {
            "code": "duplicate_view_leakage",
            "severity": "critical",
            "rule": (
                "Matched-repetition rows are curated views of scaling streams; "
                "do not train on both views as independent observations."
            ),
        },
        {
            "code": "outcome_feature_leakage",
            "severity": "critical",
            "rule": (
                "Only feature_allowlist columns are admissible at decision time; "
                "labels, valid-sector rates, recovered support, runtime, realized "
                "cost, status, and job IDs are outcomes/metadata."
            ),
        },
        {
            "code": "geometry_generalization",
            "severity": "high",
            "rule": (
                "Preserve chemistry_group_key and the frozen 3.0/1.1/1.5 "
                "train/validation/test geometry assignment."
            ),
        },
        {
            "code": "proxy_domain_shift",
            "severity": "high",
            "rule": (
                "Local bit-flip pilots, ideal Helios, noisy Helios, and classical "
                "MPS rows are distinct domains and cannot be pooled without a "
                "domain feature and domain-specific evaluation."
            ),
        },
    ]
    payload = {
        "schema_version": 2,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "builder_path": str(Path(__file__).resolve()),
        "builder_sha256": sha256_file(Path(__file__).resolve()),
        "controller_trained": False,
        "controller_selected": False,
        "controller_design_ready": all(
            gates[name] for name in design_gate_names
        ),
        "controller_training_ready": all(gates.values()),
        "readiness_gates": gates,
        "sources": sources,
        "schema": {
            "record_columns": RECORD_COLUMNS,
            "feature_allowlist": FEATURE_COLUMNS,
            "label_columns": LABEL_COLUMNS,
            "prohibited_feature_columns": PROHIBITED_FEATURE_COLUMNS,
            "core_training_features": CORE_TRAINING_FEATURES,
            "training_exclusion_quality_flags": sorted(
                TRAINING_EXCLUSION_FLAGS
            ),
            "primary_label": "label_error_mHa",
            "group_keys": [
                "chemistry_group_key",
                "sample_group_key",
                "split_group_key",
            ],
            "recommended_split_policy": {
                "train": "R=3.0 Å",
                "validation": "R=1.1 Å",
                "test": "R=1.5 Å",
                "status": "frozen provisional split; no controller training performed",
            },
        },
        "leakage_warnings": leakage_warnings,
        "summary": {
            "total_records": len(records),
            "usable_for_controller_training": len(usable),
            "records_by_type": dict(sorted(counts.items())),
            "records_by_recommended_split": dict(sorted(split_counts.items())),
            "records_with_missing_primary_label": sum(
                row["label_error_mHa"] is None for row in records
            ),
            "unique_chemistry_groups": len(
                {row["chemistry_group_key"] for row in records}
            ),
            "unique_sample_groups": len(
                {row["sample_group_key"] for row in records}
            ),
            "unique_split_groups": len(
                {row["split_group_key"] for row in records}
            ),
        },
        "records": records,
    }
    output = args.output.expanduser().resolve()
    csv_output = (
        args.csv_output.expanduser().resolve()
        if args.csv_output
        else output.with_suffix(".csv")
    )
    freeze_source_snapshots(sources, output.parent)
    atomic_json(output, payload)
    atomic_csv(csv_output, records)
    print(f"JSON: {output}")
    print(f"CSV:  {csv_output}")
    print(canonical(payload["summary"]))
    print(f"controller_training_ready={payload['controller_training_ready']}")


if __name__ == "__main__":
    main()
