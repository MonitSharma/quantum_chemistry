"""Zero-HQC sparse D-J-D sampler with a bounded Givens scaffold.

Unlike a G-J-G circuit, this order places a genuine cross-spin density phase
between two non-Gaussian double-excitation layers. The phase can therefore
change later double-rotation amplitudes and is not merely a diagonal feature
that is erased before measurement.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import apply_rotation, build_mp2_scores
from scripts.qat_phase_b5.screen_correlated_samplers import covariance_edges, load_base

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/double_jastrow_double_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample(
    g_edges: list[tuple[int, int]],
    g_angles: list[float],
    j_edges: list[tuple[int, int]],
    j_angles: list[float],
    doubles_a: list[tuple[int, int, int, int]],
    doubles_b: list[tuple[int, int, int, int]],
    double_angle: float,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges, g_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    for generator in doubles_a:
        state = apply_rotation(state, generator, float(double_angle), max_states)
    state = apply_jastrow(state, [[int(x) for x in edge] for edge in j_edges], j_angles)
    for generator in doubles_b:
        state = apply_rotation(state, generator, float(double_angle), max_states)
    for edge, theta in zip(g_edges, g_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--givens-edges", type=int, default=16, help="global Givens edges from the frozen generation-2 scaffold")
    parser.add_argument("--jastrow-count", type=int, default=8)
    parser.add_argument("--double-count", type=int, default=32)
    parser.add_argument("--double-angle", nargs="+", type=float, default=[0.06, 0.12])
    parser.add_argument("--jastrow-angle", nargs="+", type=float, default=[0.12, 0.24])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_edges <= 0 or args.jastrow_count <= 0 or args.double_count <= 0 or args.max_states <= 0:
        parser.error("counts, shots, and max-states must be positive")
    if any(value <= 0 for value in args.double_angle + args.jastrow_angle):
        parser.error("angles must be positive")

    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    base = load_base()
    corr = covariance_edges()
    g_edges = [tuple(int(value) for value in edge) for edge in base["graph_edges"][: args.givens_edges]]
    g_angles = [float(value) for value in base["parameters"][: args.givens_edges]]
    cross_spatial = [(i, i) for i in range(NORB)] + corr
    cross_spatial = cross_spatial[: args.jastrow_count]
    j_edges = [(int(left), int(NORB + right)) for left, right in cross_spatial]
    records, _, _ = build_mp2_scores(h1e, eri)
    double_records = records[: args.double_count * 2]
    doubles_a = [tuple(int(value) for value in row["generator"]) for row in double_records[: args.double_count]]
    doubles_b = [tuple(int(value) for value in row["generator"]) for row in double_records[args.double_count : args.double_count * 2]]
    if len(doubles_b) < args.double_count:
        raise RuntimeError("not enough distinct Hamiltonian-ranked doubles for the second layer")

    rows_by_candidate: dict[str, np.ndarray] = {}
    results = []
    started_all = time.perf_counter()
    ordinal = 0
    for double_angle in args.double_angle:
        for jastrow_angle in args.jastrow_angle:
            candidate_id = f"double_jastrow_double_G{args.givens_edges}_D{args.double_count}_J{args.jastrow_count}_D{args.double_count}_Dtheta{double_angle:g}_Jtheta{jastrow_angle:g}"
            started = time.perf_counter()
            record = {
                "candidate_id": candidate_id,
                "givens_edge_count": int(args.givens_edges),
                "jastrow_edge_count": int(args.jastrow_count),
                "double_count_per_layer": int(args.double_count),
                "double_angle": float(double_angle),
                "jastrow_angle": float(jastrow_angle),
                "status": "COMPLETED",
            }
            try:
                rows, state_metrics = sample(g_edges, g_angles, j_edges, [float(jastrow_angle)] * len(j_edges), doubles_a, doubles_b, float(double_angle), args.shots, 20260824 + ordinal, args.max_states)
                rows_by_candidate[candidate_id] = rows
                record["state_metrics"] = state_metrics
                record["analysis"] = analyze(rows, h1e, eri, ecore)
            except Exception as exc:
                record["status"] = "RUNTIME_OR_STATE_LIMIT"
                record["error"] = f"{type(exc).__name__}: {exc}"
            record["wall_time_s"] = time.perf_counter() - started
            results.append(record)
            ordinal += 1

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DOUBLE_JASTROW_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "base_candidate": "generation_2_hybrid_angle_3",
        "selection_policy": "canonical-FCIDUMP MP2-ranked mixed-spin doubles split into noncommuting layers; covariance graph selects only Jastrow edges",
        "recovery_policy": "frequency-ranked measured support only; no public or DMRG determinant padding",
        "shots_per_candidate": int(args.shots),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "g_edges": [list(edge) for edge in g_edges],
        "jastrow_edges": [list(edge) for edge in j_edges],
        "double_layer_a": [list(generator) for generator in doubles_a],
        "double_layer_b": [list(generator) for generator in doubles_b],
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
