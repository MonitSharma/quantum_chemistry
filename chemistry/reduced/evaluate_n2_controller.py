"""Freeze and audit the N2 controller evaluation protocol without training.

This program is deliberately incapable of fitting or selecting a controller.
It validates the immutable controller-v2 dataset, freezes the decision,
feature, objective, baseline, grouping, reference-domain, and prospective-test
contracts, and emits a readiness report.  A false readiness gate is a valid
scientific outcome and does not cause the audit to fail.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PRIMARY_REFERENCE_KINDS = {
    "reduced-space FCI",
    "geometry-specific reduced-space FCI",
}
SECONDARY_REFERENCE_KINDS = {
    "independent tracker HCI comparison reference",
}

CONTEXT_FEATURES = [
    "geometry_angstrom",
    "basis_variant",
    "active_space",
    "qubits",
    "n_spatial_orbitals",
    "noise_model",
    "noise_probability",
    "backend",
    "emulator_mode",
]
ACTION_FEATURES = [
    "candidate_family",
    "variant",
    "repetitions",
    "two_qubit_gates",
    "shots",
    "recovery_initialization",
    "recovery_iterations",
    "recovery_cap",
]
FEATURE_ALLOWLIST = CONTEXT_FEATURES + ACTION_FEATURES
FORBIDDEN_AT_DECISION_TIME = [
    "label_energy_Ha",
    "label_error_mHa",
    "label_postselection_error_mHa",
    "label_valid_sector_pct",
    "label_unique_joint",
    "label_cartesian_dimension",
    "label_recovered_joint",
    "label_runtime_seconds",
    "label_cost_hqc",
    "reference_energy_Ha",
    "status",
    "job_id",
    "outcome_available",
    "sample_sha256",
    "sampling_seed",
    "recovery_seed",
]

PROTOCOL = {
    "protocol_version": 1,
    "controller_decision": {
        "unit": (
            "For one pre-execution chemistry context and one declared resource "
            "kind, rank the available circuit, shot-count, and frozen recovery "
            "actions; select exactly one action before observing outcomes."
        ),
        "context_features": CONTEXT_FEATURES,
        "action_features": ACTION_FEATURES,
        "feature_allowlist": FEATURE_ALLOWLIST,
        "forbidden_at_decision_time": FORBIDDEN_AT_DECISION_TIME,
        "candidate_set_rule": (
            "Candidates must share chemistry_group_key, reference stratum, "
            "evidence domain, and resource kind. Never compare exact-FCI and "
            "external-HCI labels or actual-HQC and proxy resources in one set."
        ),
    },
    "reference_policy": {
        "primary_error_model": sorted(PRIMARY_REFERENCE_KINDS),
        "secondary_report_only": sorted(SECONDARY_REFERENCE_KINDS),
        "unknown_reference_kind": "exclude",
        "rule": (
            "External-HCI-labelled retained-MPS rows are never pooled with "
            "reduced-space exact-FCI rows. They may only receive a separately "
            "labelled descriptive evaluation."
        ),
    },
    "objective": {
        "primary_label": "label_error_mHa",
        "objective_vector": [
            {
                "name": "energy_error",
                "column": "label_error_mHa",
                "direction": "minimize",
                "weight": 0.65,
            },
            {
                "name": "invalid_sector_fraction",
                "column": "label_valid_sector_pct",
                "transform": "1 - clip(value, 0, 100) / 100",
                "direction": "minimize",
                "weight": 0.20,
            },
            {
                "name": "resource",
                "columns_in_priority_order": [
                    "label_cost_hqc",
                    "feature_gate_shot_proxy",
                    "shots",
                ],
                "direction": "minimize",
                "weight": 0.15,
            },
        ],
        "score": (
            "Within each candidate set, convert every available objective to "
            "a [0,1] midrank loss (0 best), compute "
            "0.65*error + 0.20*invalid-sector + 0.15*resource, and renormalize "
            "weights over observed objectives."
        ),
        "missing_label_policy": {
            "missing_error": "exclude from primary scoring and error metrics",
            "missing_support": "omit support term and renormalize",
            "missing_hqc": (
                "use gate-shot proxy when present, otherwise shots; tag the "
                "resource kind and never pool it with actual HQC"
            ),
            "minimum_score_terms": ["energy_error", "resource"],
            "no_imputation_from_validation_or_test": True,
        },
    },
    "splits_and_uncertainty": {
        "frozen_geometry_split": {
            "train": "R=3.0 angstrom",
            "validation": "R=1.1 angstrom",
            "test": "R=1.5 angstrom",
        },
        "indivisible_groups": [
            "chemistry_group_key",
            "sample_group_key",
            "split_group_key",
        ],
        "nested_prefix_rule": (
            "All shot prefixes and recovery views of one sample stream remain "
            "in one split and count as one uncertainty cluster."
        ),
        "uncertainty": {
            "method": "cluster bootstrap",
            "cluster": "split_group_key",
            "resamples": 2000,
            "seed": 20260727,
            "interval": "percentile 95%",
        },
    },
    "metrics": {
        "prediction": [
            "split-group-balanced MAE in mHa",
            "median absolute error in mHa",
            "90th-percentile absolute error in mHa",
        ],
        "decision": [
            "top-1 composite-score regret",
            "Pareto-front selection rate",
            "chemical-accuracy hit rate at 1.6 mHa where applicable",
            "resource-cap violation rate",
        ],
        "reporting": (
            "Report every metric by split, reference stratum, evidence domain, "
            "active space, and resource kind; no pooled headline across domains."
        ),
    },
    "non_learned_baselines": [
        {
            "name": "fewest_shots",
            "rule": "choose the candidate with the fewest declared shots",
            "tie_break": "fewest two-qubit gates, then record_id",
        },
        {
            "name": "lowest_gate_shot_proxy",
            "rule": "choose the smallest two_qubit_gates * shots",
            "tie_break": "fewest shots, then record_id",
        },
        {
            "name": "frozen_incumbent",
            "rule": (
                "prefer spanning_ansatz/reps2 with HF initialization, one "
                "recovery iteration, and no determinant cap when available"
            ),
            "tie_break": "fewest shots, then record_id",
        },
        {
            "name": "deterministic_hash_choice",
            "rule": (
                "choose the candidate with the smallest SHA-256 of "
                "protocol_hash + decision_set_key + record_id"
            ),
            "purpose": "outcome-blind chance-like baseline",
        },
    ],
    "prospective_protocol": {
        "freeze_point": (
            "Dataset hash, this protocol hash, preprocessing, features, action "
            "space, objectives, baselines, and seeds are frozen before fitting."
        ),
        "development": (
            "Fit on train groups only; validation may choose one predeclared "
            "model/configuration once; test remains sealed."
        ),
        "final_test": (
            "Evaluate the selected controller exactly once on R=1.5 test groups."
        ),
        "transfer_test": (
            "Then evaluate without retraining on a newly acquired geometry or "
            "independent emulator sample stream whose hashes were unavailable "
            "at freeze time."
        ),
        "no_retuning": (
            "Do not change features, weights, recovery policy, thresholds, "
            "candidate filtering, or seeds after validation/test outcomes."
        ),
    },
    "training_gate": {
        "required_dataset_gates": [
            "helios_ideal_completed",
            "helios_noisy_completed",
            "helios_noisy_replication_or_shot_curve",
            "three_geometry_outcomes_loaded",
            "minimum_usable_rows",
        ],
        "required_harness_gates": [
            "schema_matches",
            "no_feature_leakage",
            "group_splits_disjoint",
            "reference_policy_resolved",
            "primary_split_coverage",
            "source_snapshots_verified",
        ],
        "policy": (
            "Training and controller selection are forbidden unless every "
            "required dataset and harness gate is true."
        ),
    },
}


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_value(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_json(path: Path, payload: dict) -> None:
    atomic_text(path, json.dumps(payload, indent=2, allow_nan=False) + "\n")


def reference_stratum(reference_kind: str | None) -> str:
    if reference_kind in PRIMARY_REFERENCE_KINDS:
        return "primary_exact_fci"
    if reference_kind in SECONDARY_REFERENCE_KINDS:
        return "secondary_external_hci"
    return "excluded_unknown_reference"


def evidence_domain(row: dict) -> str:
    if row.get("record_type") == "retained_mps_baseline":
        return "retained_mps_classical"
    if row.get("record_type") == "classical_subspace_baseline":
        return "selected_subspace_classical"
    mode = row.get("emulator_mode")
    if mode == "ideal":
        return "helios_ideal"
    if mode == "noisy":
        return "helios_noisy"
    if row.get("noise_model") == "local_independent_bitflip":
        return "local_bitflip_proxy"
    return "local_ideal_proxy"


def resource_kind(row: dict) -> str:
    if row.get("label_cost_hqc") is not None:
        return "actual_hqc"
    if row.get("feature_gate_shot_proxy") is not None:
        return "gate_shot_proxy"
    if row.get("shots") is not None:
        return "shots_only"
    return "missing_resource"


def group_split_violations(rows: list[dict], key: str) -> list[dict]:
    assignments: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        value = row.get(key)
        split = row.get("recommended_split")
        if value and split:
            assignments[str(value)].add(str(split))
    return [
        {"group_key": group, "splits": sorted(splits)}
        for group, splits in sorted(assignments.items())
        if len(splits) > 1
    ]


def verify_snapshots(dataset: dict) -> tuple[list[dict], list[dict]]:
    checked = []
    failures = []
    for source in dataset.get("sources", []):
        if source.get("status") != "loaded":
            continue
        path_text = source.get("snapshot_path")
        expected = source.get("snapshot_sha256")
        if not path_text or not expected:
            failures.append(
                {"name": source.get("name"), "reason": "snapshot metadata missing"}
            )
            continue
        path = Path(path_text)
        if not path.is_file():
            failures.append(
                {
                    "name": source.get("name"),
                    "path": path_text,
                    "reason": "snapshot file missing",
                }
            )
            continue
        actual = sha256_file(path)
        entry = {
            "name": source.get("name"),
            "path": path_text,
            "expected_sha256": expected,
            "actual_sha256": actual,
        }
        checked.append(entry)
        if actual != expected:
            failures.append({**entry, "reason": "snapshot hash mismatch"})
    return checked, failures


def audit_dataset(dataset: dict, dataset_path: Path) -> dict:
    schema = dataset.get("schema", {})
    records = dataset.get("records", [])
    usable = [row for row in records if row.get("usable_for_controller_training")]
    ids = [row.get("record_id") for row in records]

    schema_features = schema.get("feature_allowlist", [])
    prohibited = set(schema.get("prohibited_feature_columns", []))
    leakage_features = sorted(
        (set(FEATURE_ALLOWLIST) & prohibited)
        | (set(schema_features) & set(FORBIDDEN_AT_DECISION_TIME))
    )
    schema_matches = (
        dataset.get("schema_version") == 2
        and set(schema_features) == set(FEATURE_ALLOWLIST)
        and schema.get("primary_label") == "label_error_mHa"
        and len(ids) == len(set(ids))
        and None not in ids
    )

    group_violations = {
        key: group_split_violations(usable, key)
        for key in (
            "chemistry_group_key",
            "sample_group_key",
            "split_group_key",
        )
    }
    reference_counts = Counter(
        reference_stratum(row.get("reference_kind")) for row in usable
    )
    reference_kind_counts = Counter(
        str(row.get("reference_kind")) for row in usable
    )
    primary = [
        row
        for row in usable
        if reference_stratum(row.get("reference_kind")) == "primary_exact_fci"
    ]
    primary_split_rows = Counter(row.get("recommended_split") for row in primary)
    primary_split_groups = {
        split: len(
            {
                row.get("split_group_key")
                for row in primary
                if row.get("recommended_split") == split
            }
        )
        for split in ("train", "validation", "test")
    }
    unknown_usable = [
        row.get("record_id")
        for row in usable
        if reference_stratum(row.get("reference_kind"))
        == "excluded_unknown_reference"
    ]
    snapshots_checked, snapshot_failures = verify_snapshots(dataset)

    harness_gates = {
        "schema_matches": schema_matches,
        "no_feature_leakage": not leakage_features,
        "group_splits_disjoint": not any(group_violations.values()),
        "reference_policy_resolved": not unknown_usable,
        "primary_split_coverage": all(
            primary_split_groups[split] >= 1
            for split in ("train", "validation", "test")
        ),
        "source_snapshots_verified": (
            bool(snapshots_checked) and not snapshot_failures
        ),
    }
    required_dataset_gates = PROTOCOL["training_gate"]["required_dataset_gates"]
    dataset_gates = {
        name: bool(dataset.get("readiness_gates", {}).get(name))
        for name in required_dataset_gates
    }
    blocking_reasons = [
        f"dataset gate false: {name}"
        for name, passed in dataset_gates.items()
        if not passed
    ] + [
        f"harness gate false: {name}"
        for name, passed in harness_gates.items()
        if not passed
    ]

    domain_counts = Counter(evidence_domain(row) for row in usable)
    resource_counts = Counter(resource_kind(row) for row in usable)
    eligible = all(dataset_gates.values()) and all(harness_gates.values())
    return {
        "audit_schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(dataset_path.resolve()),
            "sha256": sha256_file(dataset_path),
            "schema_version": dataset.get("schema_version"),
            "record_count": len(records),
            "usable_row_count": len(usable),
            "controller_training_ready_recorded": bool(
                dataset.get("controller_training_ready")
            ),
            "controller_trained_recorded": bool(dataset.get("controller_trained")),
            "controller_selected_recorded": bool(
                dataset.get("controller_selected")
            ),
        },
        "protocol": {
            "sha256": sha256_value(PROTOCOL),
            "version": PROTOCOL["protocol_version"],
        },
        "counts": {
            "reference_strata": dict(sorted(reference_counts.items())),
            "reference_kinds": dict(sorted(reference_kind_counts.items())),
            "primary_rows_by_split": dict(sorted(primary_split_rows.items())),
            "primary_split_groups": primary_split_groups,
            "usable_rows_by_evidence_domain": dict(sorted(domain_counts.items())),
            "usable_rows_by_resource_kind": dict(sorted(resource_counts.items())),
        },
        "leakage_audit": {
            "feature_violations": leakage_features,
            "group_split_violations": group_violations,
        },
        "reference_audit": {
            "primary_exact_fci_rows": len(primary),
            "secondary_report_only_rows": reference_counts.get(
                "secondary_external_hci", 0
            ),
            "unknown_usable_record_ids": unknown_usable,
        },
        "snapshot_audit": {
            "checked": snapshots_checked,
            "failures": snapshot_failures,
        },
        "dataset_gates": dataset_gates,
        "harness_gates": harness_gates,
        "controller_training_eligible": eligible,
        "controller_training_performed": False,
        "controller_selection_performed": False,
        "blocking_reasons": blocking_reasons,
        "status": (
            "READY_FOR_SEPARATE_FROZEN_TRAINER"
            if eligible
            else "TRAINING_INTENTIONALLY_BLOCKED"
        ),
    }


def markdown_report(audit: dict) -> str:
    dataset = audit["dataset"]
    counts = audit["counts"]
    lines = [
        "# Frozen N2 controller evaluation audit",
        "",
        f"Status: **{audit['status']}**",
        "",
        "No controller was trained or selected by this harness.",
        "",
        "## Frozen identities",
        "",
        f"- Dataset SHA-256: `{dataset['sha256']}`",
        f"- Protocol SHA-256: `{audit['protocol']['sha256']}`",
        f"- Dataset records: {dataset['record_count']}",
        f"- Dataset-marked usable rows: {dataset['usable_row_count']}",
        "",
        "## Reference separation",
        "",
        (
            f"- Primary exact/reduced-FCI rows: "
            f"{audit['reference_audit']['primary_exact_fci_rows']}"
        ),
        (
            f"- Secondary external-HCI rows (report-only): "
            f"{audit['reference_audit']['secondary_report_only_rows']}"
        ),
        "- External-HCI MPS errors are not pooled into the primary error model.",
        "",
        "## Leakage and split audit",
        "",
    ]
    for name, value in audit["harness_gates"].items():
        lines.append(f"- `{name}`: **{'PASS' if value else 'FAIL'}**")
    lines.extend(["", "Primary split groups:"])
    for split, count in counts["primary_split_groups"].items():
        rows = counts["primary_rows_by_split"].get(split, 0)
        lines.append(f"- {split}: {rows} rows, {count} indivisible groups")
    lines.extend(["", "## Training gate", ""])
    for name, value in audit["dataset_gates"].items():
        lines.append(f"- `{name}`: **{'PASS' if value else 'FAIL'}**")
    if audit["blocking_reasons"]:
        lines.extend(["", "Blocking reasons:"])
        lines.extend(f"- {reason}" for reason in audit["blocking_reasons"])
    lines.extend(
        [
            "",
            "## Prospective rule",
            "",
            (
                "After every gate passes, a separate trainer may fit train groups, "
                "use validation once to choose one predeclared configuration, open "
                "the R=1.5 test once, and then run a no-retuning transfer test on "
                "a genuinely new geometry or independent emulator stream."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset_path = args.dataset.expanduser().resolve()
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    output_dir = args.output_dir.expanduser().resolve()
    contract = {
        **PROTOCOL,
        "protocol_sha256": sha256_value(PROTOCOL),
        "harness_path": str(Path(__file__).resolve()),
        "harness_sha256": sha256_file(Path(__file__).resolve()),
    }
    audit = audit_dataset(dataset, dataset_path)
    audit["harness_sha256"] = contract["harness_sha256"]
    atomic_json(output_dir / "CONTROLLER_EVALUATION_CONTRACT.json", contract)
    atomic_json(output_dir / "CONTROLLER_EVALUATION_AUDIT.json", audit)
    atomic_text(
        output_dir / "CONTROLLER_EVALUATION_REPORT.md",
        markdown_report(audit),
    )
    print(json.dumps(
        {
            "status": audit["status"],
            "dataset_sha256": audit["dataset"]["sha256"],
            "protocol_sha256": audit["protocol"]["sha256"],
            "blocking_reasons": audit["blocking_reasons"],
        },
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
