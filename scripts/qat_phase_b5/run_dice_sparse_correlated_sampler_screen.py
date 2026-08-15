"""Run a zero-HQC exact-sparse G-J-G screen with Dice-derived Jastrow edges.

Dice support is used only to choose held-out occupation-covariance edges.  The
sampled determinants are generated from the frozen generation-2 Givens
scaffold, and recovery uses measured support only.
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
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.run_dice_correlation_sampler_screen import (
    build_spec,
    load_base,
    analyze,
)
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import (
    HF,
    apply_givens,
    apply_jastrow,
)

NORB = 20
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/dice_support_correlation_graph.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_sparse_correlated_sampler_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample_sparse(spec, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    started = time.perf_counter()
    for edge, theta in zip(spec.g1_edges, spec.g1_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    for _ in range(spec.jastrow_layers):
        state = apply_jastrow(state, [list(edge) for edge in spec.jastrow_edges], list(spec.jastrow_angles))
    for edge, theta in zip(spec.g2_edges, spec.g2_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has invalid norm")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices],
        dtype=bool,
    )
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "wall_time_s": float(time.perf_counter() - started),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--family", choices=("cross_spin", "same_spin", "combined"), default="cross_spin")
    parser.add_argument("--counts", nargs="+", type=int, default=[8, 16, 24])
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--scales", nargs="+", type=float, default=[1.0, 2.0])
    parser.add_argument("--angle-mode", choices=("uniform", "covariance"), default="covariance")
    parser.add_argument("--graph", type=Path, default=GRAPH)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.counts + args.layers + args.scales):
        parser.error("shots, max-states, counts, layers, and scales must be positive")

    graph_path = args.graph if args.graph.is_absolute() else ROOT / args.graph
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    base = load_base()
    h1e, eri, ecore = load_integrals()
    results: list[dict] = []
    arrays: dict[str, np.ndarray] = {}
    ordinal = 0
    started_all = time.perf_counter()
    for count in args.counts:
        for layers in args.layers:
            for scale in args.scales:
                spec = build_spec(base, graph, args.family, int(count), int(layers), float(scale), args.angle_mode, graph_path)
                row = {"candidate_id": spec.candidate_id, "status": "COMPLETED"}
                started = time.perf_counter()
                try:
                    samples, metrics = sample_sparse(spec, args.shots, 20260930 + ordinal, args.max_states)
                    arrays[spec.candidate_id] = samples
                    row["state_metrics"] = metrics
                    row["analysis"] = analyze(spec, samples, h1e, eri, ecore)
                except Exception as exc:
                    row["status"] = "RUNTIME_OR_STATE_LIMIT"
                    row["error"] = f"{type(exc).__name__}: {exc}"
                row["wall_time_s"] = float(time.perf_counter() - started)
                results.append(row)
                ordinal += 1

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_SPARSE_CORRELATED_SAMPLER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "backend": "exact_sparse_joint_determinant_state",
        "graph_source": str(graph_path.relative_to(ROOT)),
        "graph_sha256": sha256(graph_path),
        "family": args.family,
        "counts": [int(value) for value in args.counts],
        "layers": [int(value) for value in args.layers],
        "scales": [float(value) for value in args.scales],
        "angle_mode": args.angle_mode,
        "shots_per_candidate": int(args.shots),
        "max_states": int(args.max_states),
        "proposal_policy": "Dice top-10,000 held-out weighted occupation covariance selects Jastrow edges; samples and recovery contain measured support only",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started_all),
        "results": results,
        "command": " ".join(sys.argv),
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
                "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500"),
            }
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
