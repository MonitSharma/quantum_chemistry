"""Deterministic nested-prefix analysis for completed N2 Helios executions."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from compare_sampling_baselines import (
    atomic_json,
    quantum_postselection_row,
    quantum_recovery_row,
    sha256_file,
)
from run_n2_tournament import load_system


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--stages", nargs="+", required=True)
    parser.add_argument("--prefix-shots", type=int, nargs="+", default=[100, 500, 2000])
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    prefixes = sorted(set(args.prefix_shots))
    if not prefixes or prefixes[0] < 1:
        raise ValueError("--prefix-shots must contain positive integers")
    system_path = args.system.expanduser().resolve()
    manifest_path = args.manifest.expanduser().resolve()
    system = load_system(system_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = []
    for stage in args.stages:
        record = manifest.get("stages", {}).get(stage)
        if not record or record.get("status") != "completed":
            raise RuntimeError(f"{stage} is not a completed manifest stage")
        sample_path = Path(record["raw_samples"]["path"]).expanduser().resolve()
        observed_hash = sha256_file(sample_path)
        if observed_hash != record["raw_samples"]["sha256"]:
            raise RuntimeError(f"raw-sample hash mismatch for {stage}")
        with np.load(sample_path, allow_pickle=False) as archive:
            shots = np.asarray(archive["shots"], dtype=np.uint8)
        if len(shots) != record["observed_shots"]:
            raise RuntimeError(f"returned-shot mismatch for {stage}")
        for prefix in prefixes:
            if prefix > len(shots):
                continue
            subset = shots[:prefix]
            for row in (
                quantum_postselection_row(system, stage, subset, sample_path),
                quantum_recovery_row(system, stage, subset, sample_path),
            ):
                row["mode"] = record["mode"]
                row["replication_id"] = record.get("replication_id", "primary")
                row["job_id"] = record["job_ref"]["id"]
                row["result_id"] = record["result_refs"][0]["id"]
                row["actual_hqc_full_execution"] = float(
                    record["result_refs"][0]["cost"]
                )
                row["nested_prefix_policy"] = "first N shots in acquisition order"
                rows.append(row)

    groups = defaultdict(list)
    for row in rows:
        groups[(row["mode"], row["view"], row["shots"])].append(row)
    variance = []
    for key, members in sorted(groups.items()):
        errors = np.asarray([row["error_mHa"] for row in members], dtype=float)
        independent_ids = {
            (row["job_id"], row["replication_id"]) for row in members
        }
        variance.append(
            {
                "mode": key[0],
                "view": key[1],
                "shots": key[2],
                "n_independent_executions": len(independent_ids),
                "mean_error_mHa": float(errors.mean()),
                "sample_variance_mHa2": (
                    float(errors.var(ddof=1)) if len(independent_ids) >= 2 else None
                ),
                "status": (
                    "estimated"
                    if len(independent_ids) >= 2
                    else "requires at least two independent executions"
                ),
            }
        )
    payload = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "system_path": str(system_path),
        "system_sha256": sha256_file(system_path),
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "prefixes_predeclared": prefixes,
        "recovery_policy": {
            "initialization": "hf",
            "iterations": 1,
            "cap": None,
            "seed": 0,
        },
        "rows": rows,
        "replicate_variance": variance,
    }
    atomic_json(args.output.expanduser().resolve(), payload)
    print(f"Wrote {args.output.expanduser().resolve()}")


if __name__ == "__main__":
    main()
