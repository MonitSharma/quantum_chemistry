"""Compare N2 spanning ansatz repetitions on strictly matched local streams.

The comparison is intentionally a reporting layer over ``optimize_n2_scaling``
artifacts.  It does not resample or rerun S-CORE.  A fixed recovery iteration
is selected from each saved S-CORE history, allowing the already-computed
reps=3 streams to be compared without outcome-dependent iteration selection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, required=True)
    parser.add_argument("--fixed-score-iteration", type=int, default=1)
    parser.add_argument(
        "--minimum-relative-improvement",
        type=float,
        default=0.20,
        help="Required fractional mean-error reduction to justify extra gates",
    )
    parser.add_argument("--out-dir", type=Path)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def candidate_artifact(directory: Path, candidate_id: str) -> dict:
    json_path = directory / "candidates" / f"{candidate_id}.json"
    npz_path = directory / "candidates" / f"{candidate_id}.npz"
    return {
        "metadata_path": str(json_path),
        "metadata_sha256": sha256(json_path),
        "parameters_path": str(npz_path),
        "parameters_sha256": sha256(npz_path),
    }


def recovery_key(
    size: str,
    reps: int,
    shots: int,
    sampling_seed: int,
    initialization: str,
    cap: int,
    iteration: int,
) -> tuple:
    return (size, reps, shots, sampling_seed, initialization, cap, iteration)


def load_recovery_overrides(root: Path) -> dict:
    path = root / "recovery_policy_v1" / "RECOVERY_POLICY_RESULTS.json"
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    overrides = {}
    for row in payload.get("all_rows", []):
        key = recovery_key(
            row["size"],
            int(row["reps"]),
            int(row["shots"]),
            int(row["sampling_seed"]),
            row["initialization"],
            int(row["cap"]),
            int(row["iteration"]),
        )
        overrides[key] = row
    return overrides


def load_rows(
    directory: Path, fixed_iteration: int, recovery_overrides: dict
) -> list[dict]:
    rows = []
    for path in sorted((directory / "evaluations").glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        history = raw["score"]["history_Ha"]
        if len(history) < fixed_iteration:
            continue
        evaluation = raw["evaluation"]
        candidate = raw["candidate"]
        override = recovery_overrides.get(
            recovery_key(
                raw["size"],
                int(candidate["reps"]),
                int(evaluation["shots"]),
                int(evaluation["sampling_seed"]),
                evaluation["score_initialization"],
                int(evaluation["score_cap"]),
                fixed_iteration,
            )
        )
        error = (
            float(history[fixed_iteration - 1]) - float(raw["postselection"]["energy_Ha"])
            + float(raw["postselection"]["error_mHa"]) / 1000.0
        ) * 1000.0
        rows.append(
            {
                "source_evaluation": str(path),
                "size": raw["size"],
                "reps": int(candidate["reps"]),
                "candidate_id": candidate["candidate_id"],
                "circuit_sha256": candidate["circuit_sha256"],
                "two_qubit_gates": int(candidate["two_qubit_gates"]),
                "shots": int(evaluation["shots"]),
                "sampling_seed": int(evaluation["sampling_seed"]),
                "noise": float(evaluation["noise"]),
                "score_initialization": evaluation["score_initialization"],
                "recovery_seed": int(evaluation["recovery_seed"]),
                "score_cap": int(evaluation["score_cap"]),
                "fixed_score_iteration": fixed_iteration,
                "score_error_mHa": error,
                "postselection_error_mHa": float(
                    raw["postselection"]["error_mHa"]
                ),
                "valid_shots_pct": float(raw["diagnostics"]["valid_shots_pct"]),
                "valid_unique_joint": int(
                    raw["diagnostics"]["valid_unique_joint_configurations"]
                ),
                "recovered_joint": int(
                    override["recovery"]["joint_determinants"]
                    if override is not None
                    else raw["score"]["recovered_joint_configurations"]
                ),
                "support_source": (
                    "fixed-policy recovery audit"
                    if override is not None
                    else "source evaluation"
                ),
            }
        )
    return rows


def match_key(row: dict) -> tuple:
    return (
        row["size"],
        row["shots"],
        row["sampling_seed"],
        row["noise"],
        row["score_initialization"],
        row["recovery_seed"],
        row["score_cap"],
        row["fixed_score_iteration"],
    )


def aggregate(rows: list[dict]) -> dict:
    errors = np.asarray([row["score_error_mHa"] for row in rows])
    return {
        "replicates": len(rows),
        "mean_score_error_mHa": float(errors.mean()),
        "std_score_error_mHa": float(errors.std()),
        "worst_score_error_mHa": float(errors.max()),
        "mean_postselection_error_mHa": float(
            np.mean([row["postselection_error_mHa"] for row in rows])
        ),
        "mean_valid_shots_pct": float(
            np.mean([row["valid_shots_pct"] for row in rows])
        ),
        "mean_valid_unique_joint": float(
            np.mean([row["valid_unique_joint"] for row in rows])
        ),
        "mean_recovered_joint": float(
            np.mean([row["recovered_joint"] for row in rows])
        ),
    }


def main() -> None:
    args = parse_args()
    if args.fixed_score_iteration < 1:
        raise ValueError("--fixed-score-iteration must be positive")
    if not 0 <= args.minimum_relative_improvement < 1:
        raise ValueError("--minimum-relative-improvement must be in [0,1)")

    analysis_dir = args.analysis_dir.expanduser().resolve()
    root = analysis_dir / "scaling_24q_28q"
    recovery_overrides = load_recovery_overrides(root)
    directories = {
        ("24q", 2): root / "24q_reps2_matched_v1",
        ("24q", 3): root / "24q_reps3_confirm_v2",
        ("28q", 2): root / "28q_reps2_matched_v1",
        ("28q", 3): root / "28q_reps3_confirm_v2",
    }
    all_rows = []
    inventories = []
    for (size, reps), directory in directories.items():
        rows = (
            load_rows(directory, args.fixed_score_iteration, recovery_overrides)
            if directory.is_dir()
            else []
        )
        artifact_times = [
            path.stat().st_mtime
            for path in directory.rglob("*")
            if path.is_file()
        ] if directory.is_dir() else []
        all_rows.extend(rows)
        inventories.append(
            {
                "size": size,
                "reps": reps,
                "directory": str(directory),
                "exists": directory.is_dir(),
                "usable_evaluations": len(rows),
                "shots": sorted({row["shots"] for row in rows}),
                "sampling_seeds": sorted({row["sampling_seed"] for row in rows}),
                "approximate_artifact_span_minutes": (
                    (max(artifact_times) - min(artifact_times)) / 60.0
                    if artifact_times
                    else None
                ),
            }
        )

    by_reps = {(row["reps"], match_key(row)): row for row in all_rows}
    pairs = []
    for key in sorted(
        set(k for reps, k in by_reps if reps == 2)
        & set(k for reps, k in by_reps if reps == 3)
    ):
        row2 = by_reps[(2, key)]
        row3 = by_reps[(3, key)]
        pairs.append(
            {
                "size": row2["size"],
                "shots": row2["shots"],
                "sampling_seed": row2["sampling_seed"],
                "reps2": row2,
                "reps3": row3,
                "error_reduction_mHa": (
                    row2["score_error_mHa"] - row3["score_error_mHa"]
                ),
                "relative_error_reduction": (
                    (row2["score_error_mHa"] - row3["score_error_mHa"])
                    / row2["score_error_mHa"]
                    if row2["score_error_mHa"] > 0
                    else None
                ),
                "additional_two_qubit_gates": (
                    row3["two_qubit_gates"] - row2["two_qubit_gates"]
                ),
                "gate_shot_ratio": (
                    row3["two_qubit_gates"] / row2["two_qubit_gates"]
                ),
            }
        )

    grouped = defaultdict(list)
    for pair in pairs:
        grouped[(pair["size"], pair["shots"])].append(pair)
    comparisons = []
    for (size, shots), members in sorted(grouped.items()):
        reps2 = aggregate([member["reps2"] for member in members])
        reps3 = aggregate([member["reps3"] for member in members])
        reduction = reps2["mean_score_error_mHa"] - reps3["mean_score_error_mHa"]
        relative = (
            reduction / reps2["mean_score_error_mHa"]
            if reps2["mean_score_error_mHa"] > 0
            else None
        )
        comparisons.append(
            {
                "size": size,
                "shots": shots,
                "matched_seeds": sorted(
                    member["sampling_seed"] for member in members
                ),
                "reps2": reps2,
                "reps3": reps3,
                "mean_error_reduction_mHa": reduction,
                "relative_error_reduction": relative,
                "reps3_wins_every_seed": all(
                    member["error_reduction_mHa"] > 0 for member in members
                ),
                "additional_two_qubit_gates": members[0][
                    "additional_two_qubit_gates"
                ],
                "gate_shot_ratio": members[0]["gate_shot_ratio"],
            }
        )

    finalists = {}
    for size in ("24q", "28q"):
        complete = [
            row
            for row in comparisons
            if row["size"] == size and len(row["matched_seeds"]) >= 3
        ]
        if not complete:
            finalists[size] = {
                "status": "pending",
                "reason": "No shot level has three matched seeds.",
            }
            continue
        decision = max(complete, key=lambda row: row["shots"])
        promote = bool(
            decision["reps3_wins_every_seed"]
            and decision["relative_error_reduction"]
            >= args.minimum_relative_improvement
        )
        chosen_reps = 3 if promote else 2
        chosen = next(
            pair[f"reps{chosen_reps}"]
            for pair in pairs
            if pair["size"] == size
            and pair["shots"] == decision["shots"]
            and pair["sampling_seed"] == decision["matched_seeds"][0]
        )
        directory = directories[(size, chosen_reps)]
        finalists[size] = {
            "status": "frozen",
            "decision_shots": decision["shots"],
            "rule": (
                "Promote reps3 only when it reduces mean fixed-policy error by "
                f"at least {args.minimum_relative_improvement:.0%} and wins every seed."
            ),
            "selected_reps": chosen_reps,
            "reps3_promoted": promote,
            "candidate_id": chosen["candidate_id"],
            "circuit_sha256": chosen["circuit_sha256"],
            "two_qubit_gates": chosen["two_qubit_gates"],
            "gate_shot_cost_proxy": (
                chosen["two_qubit_gates"] * decision["shots"]
            ),
            "candidate_artifact": candidate_artifact(
                directory, chosen["candidate_id"]
            ),
        }

    payload = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_dir": str(analysis_dir),
        "policy": {
            "fixed_score_iteration": args.fixed_score_iteration,
            "minimum_relative_improvement": args.minimum_relative_improvement,
            "matching_fields": [
                "size",
                "shots",
                "sampling_seed",
                "noise",
                "score_initialization",
                "recovery_seed",
                "score_cap",
            ],
            "cost_proxy": "two_qubit_gates * shots",
            "runtime": "not recorded by source driver",
        },
        "inventory": inventories,
        "matched_pairs": pairs,
        "comparisons": comparisons,
        "finalists": finalists,
    }
    out_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else root / "reps2_vs_reps3_matched"
    )
    atomic_json(out_dir / "REPETITION_COMPARISON.json", payload)

    lines = [
        "# Matched N2 reps2 versus reps3 comparison",
        "",
        f"Fixed S-CORE iteration: `{args.fixed_score_iteration}`.",
        "Runtime was not recorded by the source scaling driver; gate × shot count "
        "is reported only as a cost proxy, not as an HQC estimate.",
        "",
        "| Size | Shots | Seeds | reps2 error | reps3 error | "
        "Valid joint (r2/r3) | Recovered joint (r2/r3) | Reduction | "
        "reps3 gate ratio | Every-seed win |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in comparisons:
        lines.append(
            f"| {row['size']} | {row['shots']} | "
            f"{len(row['matched_seeds'])} | "
            f"{row['reps2']['mean_score_error_mHa']:.3f} ± "
            f"{row['reps2']['std_score_error_mHa']:.3f} mHa | "
            f"{row['reps3']['mean_score_error_mHa']:.3f} ± "
            f"{row['reps3']['std_score_error_mHa']:.3f} mHa | "
            f"{row['reps2']['mean_valid_unique_joint']:.1f}/"
            f"{row['reps3']['mean_valid_unique_joint']:.1f} | "
            f"{row['reps2']['mean_recovered_joint']:.1f}/"
            f"{row['reps3']['mean_recovered_joint']:.1f} | "
            f"{row['mean_error_reduction_mHa']:.3f} mHa "
            f"({row['relative_error_reduction']:.1%}) | "
            f"{row['gate_shot_ratio']:.3f}× | "
            f"{'yes' if row['reps3_wins_every_seed'] else 'no'} |"
        )
    lines.extend(["", "## Frozen decisions", ""])
    for size, finalist in finalists.items():
        if finalist["status"] == "pending":
            lines.append(f"- **{size}: pending.** {finalist['reason']}")
        else:
            lines.append(
                f"- **{size}: reps{finalist['selected_reps']}**, "
                f"{finalist['two_qubit_gates']} two-qubit gates, circuit "
                f"`{finalist['circuit_sha256']}`."
            )
    (out_dir / "REPETITION_COMPARISON.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(out_dir / "REPETITION_COMPARISON.json")
    print(out_dir / "REPETITION_COMPARISON.md")


if __name__ == "__main__":
    main()
