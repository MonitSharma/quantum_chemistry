"""Zero-HQC sparse screen with an explicit final measurement-basis rotation.

The frozen generation-2 G-J-G scaffold is followed by a spin-balanced orbital
rotation layer.  The final layer is treated as a measurement-basis change, not
as a new chemistry-informed proposal set: it uses a deterministic spatial
chain and the same angles in the alpha and beta blocks.  Samples are the only
source of the fixed-budget recovery space.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import (
    HF,
    NELEC,
    NORB,
    analyze,
    apply_givens,
    apply_jastrow,
    load_fcidump,
)
from scripts.qat_phase_b5.screen_correlated_samplers import build_spec, covariance_edges, load_base

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/rotated_measurement_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def measurement_edges(count: int) -> list[tuple[int, int]]:
    """Return a fixed, non-chemistry-selected spatial chain prefix."""
    if count <= 0 or count > NORB - 1:
        raise ValueError(f"measurement edge count must be in [1, {NORB - 1}]")
    return [(index, index + 1) for index in range(count)]


def sample_rotated(
    spec,
    spatial_edges: list[tuple[int, int]],
    angle_scale: float,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(spec.g1_edges, spec.g1_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    for _ in range(int(spec.jastrow_layers)):
        state = apply_jastrow(state, list(spec.jastrow_edges), list(spec.jastrow_angles))
    for edge, theta in zip(spec.g2_edges, spec.g2_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)

    # Apply the same final orbital-basis rotation in both spin sectors.  A
    # short deterministic ramp avoids treating the rotation as an optimized
    # chemistry ansatz while making the layer distinct from the scaffold.
    for index, (left, right) in enumerate(spatial_edges):
        theta = float(angle_scale * (1.0 - 0.04 * index))
        state = apply_givens(state, left, right, theta, max_states)
        state = apply_givens(state, NORB + left, NORB + right, theta, max_states)

    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices],
        dtype=bool,
    )
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a bounded rotated-measurement sparse screen.")
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=2000)
    parser.add_argument("--jastrow-counts", nargs="+", type=int, default=[8])
    parser.add_argument("--jastrow-layers", nargs="+", type=int, default=[1])
    parser.add_argument("--measurement-counts", nargs="+", type=int, default=[8, 12])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0:
        parser.error("shots and max-states must be positive")
    if any(value <= 0 for value in args.jastrow_counts + args.jastrow_layers + args.measurement_counts + args.angle_scales):
        parser.error("all counts and angle scales must be positive")

    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    base = load_base()
    corr = covariance_edges()
    rows_by_candidate: dict[str, np.ndarray] = {}
    results: list[dict] = []
    started_all = time.perf_counter()
    ordinal = 0
    for jastrow_count in args.jastrow_counts:
        for layer in args.jastrow_layers:
            spec = build_spec(base, corr, "cross_spin", int(jastrow_count), layer=int(layer))
            for measurement_count in args.measurement_counts:
                edges = measurement_edges(int(measurement_count))
                for angle_scale in args.angle_scales:
                    candidate_id = f"rotated_measurement_cross{jastrow_count}_L{layer}_M{measurement_count}_S{angle_scale:g}"
                    started = time.perf_counter()
                    record = {
                        "candidate_id": candidate_id,
                        "jastrow_count": int(jastrow_count),
                        "jastrow_layers": int(layer),
                        "measurement_edge_count": int(measurement_count),
                        "measurement_spatial_edges": [[int(left), int(right)] for left, right in edges],
                        "measurement_angle_scale": float(angle_scale),
                    }
                    try:
                        rows, state_metrics = sample_rotated(spec, edges, float(angle_scale), args.shots, 20260822 + ordinal, args.max_states)
                        rows_by_candidate[candidate_id] = rows
                        record["state_metrics"] = state_metrics
                        record["analysis"] = analyze(rows, h1e, eri, ecore)
                        record["status"] = "completed"
                    except RuntimeError as exc:
                        record["status"] = "state_bound_exceeded"
                        record["error"] = str(exc)
                    record["wall_time_s"] = time.perf_counter() - started
                    results.append(record)
                    ordinal += 1

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    source_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_ROTATED_MEASUREMENT_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "base_candidate": "generation_2_hybrid_angle_3",
        "selection_policy": "frozen G-J-G scaffold followed by a deterministic spin-balanced orbital measurement-basis rotation",
        "recovery_policy": "frequency-ranked measured support only; no public determinant padding",
        "shots_per_candidate": int(args.shots),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "max_states": int(args.max_states),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": source_commit,
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "summary": [
            {
                "candidate": row["candidate_id"],
                "status": row["status"],
                "states": row.get("state_metrics", {}).get("state_count"),
                "unique": row.get("analysis", {}).get("unique_valid_determinants"),
                "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"),
            }
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
