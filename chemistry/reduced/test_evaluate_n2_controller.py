from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_n2_controller import (
    PRIMARY_REFERENCE_KINDS,
    PROTOCOL,
    audit_dataset,
    canonical,
    reference_stratum,
    sha256_value,
)


def make_row(record_id: str, split: str, group: str, reference: str) -> dict:
    return {
        "record_id": record_id,
        "record_type": "three_geometry_pilot",
        "recommended_split": split,
        "chemistry_group_key": f"chem-{group}",
        "sample_group_key": f"sample-{group}",
        "split_group_key": f"split-{group}",
        "reference_kind": reference,
        "usable_for_controller_training": True,
        "shots": 500,
        "two_qubit_gates": 100,
        "feature_gate_shot_proxy": 50000,
        "label_cost_hqc": None,
        "emulator_mode": None,
        "noise_model": "none",
    }


def make_dataset(snapshot: Path) -> dict:
    digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    rows = [
        make_row("train", "train", "train", "reduced-space FCI"),
        make_row(
            "validation",
            "validation",
            "validation",
            "geometry-specific reduced-space FCI",
        ),
        make_row("test", "test", "test", "reduced-space FCI"),
        make_row(
            "secondary",
            "train",
            "secondary",
            "independent tracker HCI comparison reference",
        ),
    ]
    gates = {
        name: True
        for name in PROTOCOL["training_gate"]["required_dataset_gates"]
    }
    return {
        "schema_version": 2,
        "controller_training_ready": True,
        "controller_trained": False,
        "controller_selected": False,
        "readiness_gates": gates,
        "schema": {
            "feature_allowlist": list(
                PROTOCOL["controller_decision"]["feature_allowlist"]
            ),
            "prohibited_feature_columns": [
                "label_error_mHa",
                "label_cost_hqc",
                "status",
            ],
            "primary_label": "label_error_mHa",
        },
        "sources": [
            {
                "name": "fixture",
                "status": "loaded",
                "snapshot_path": str(snapshot),
                "snapshot_sha256": digest,
            }
        ],
        "records": rows,
    }


class ControllerEvaluationTests(unittest.TestCase):
    def test_protocol_hash_is_canonical_and_stable(self):
        self.assertEqual(
            sha256_value(PROTOCOL),
            hashlib.sha256(canonical(PROTOCOL).encode("utf-8")).hexdigest(),
        )

    def test_reference_policy_separates_external_hci(self):
        self.assertTrue(
            all(reference_stratum(kind) == "primary_exact_fci"
                for kind in PRIMARY_REFERENCE_KINDS)
        )
        self.assertEqual(
            reference_stratum("independent tracker HCI comparison reference"),
            "secondary_external_hci",
        )

    def test_ready_fixture_passes_without_training(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            snapshot = root / "source.json"
            snapshot.write_text("{}\n", encoding="utf-8")
            dataset = make_dataset(snapshot)
            path = root / "dataset.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")
            audit = audit_dataset(dataset, path)
        self.assertTrue(audit["controller_training_eligible"])
        self.assertFalse(audit["controller_training_performed"])
        self.assertFalse(audit["controller_selection_performed"])
        self.assertEqual(
            audit["reference_audit"]["secondary_report_only_rows"], 1
        )

    def test_noisy_response_gate_blocks_training(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            snapshot = root / "source.json"
            snapshot.write_text("{}\n", encoding="utf-8")
            dataset = make_dataset(snapshot)
            dataset["readiness_gates"][
                "helios_noisy_replication_or_shot_curve"
            ] = False
            path = root / "dataset.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")
            audit = audit_dataset(dataset, path)
        self.assertFalse(audit["controller_training_eligible"])
        self.assertIn(
            "dataset gate false: helios_noisy_replication_or_shot_curve",
            audit["blocking_reasons"],
        )

    def test_cross_split_sample_group_is_rejected(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            snapshot = root / "source.json"
            snapshot.write_text("{}\n", encoding="utf-8")
            dataset = make_dataset(snapshot)
            dataset["records"][2]["sample_group_key"] = "sample-train"
            path = root / "dataset.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")
            audit = audit_dataset(dataset, path)
        self.assertFalse(audit["harness_gates"]["group_splits_disjoint"])
        self.assertFalse(audit["controller_training_eligible"])

    def test_outcome_feature_is_rejected(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            snapshot = root / "source.json"
            snapshot.write_text("{}\n", encoding="utf-8")
            dataset = make_dataset(snapshot)
            dataset["schema"]["feature_allowlist"].append("label_error_mHa")
            path = root / "dataset.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")
            audit = audit_dataset(dataset, path)
        self.assertFalse(audit["harness_gates"]["schema_matches"])
        self.assertFalse(audit["harness_gates"]["no_feature_leakage"])


if __name__ == "__main__":
    unittest.main()
