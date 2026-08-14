"""Run a bounded exact-sparse local screen for a correlated G-J-G sampler.

This is a zero-HQC fallback for environments without the optional CUDA-Q
Python package.  It applies the same logical Givens/Jastrow specification as
the correlated-sampler screen, keeps the joint alpha/beta determinant state
explicitly, and refuses to exceed a declared state-count limit.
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
    NORB,
    apply_givens,
    apply_jastrow,
)
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.screen_correlated_samplers import (
    analyze,
    build_spec,
    covariance_edges,
    load_base,
    target_map,
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample_sparse(spec, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    started = time.perf_counter()
    for edge, theta in zip(spec.g1_edges, spec.g1_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    for _ in range(spec.jastrow_layers):
        state = apply_jastrow(state, list(spec.jastrow_edges), list(spec.jastrow_angles))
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
    parser = argparse.ArgumentParser(description="Bounded exact-sparse correlated sampler screen")
    parser.add_argument("--shots", type=int, default=2000)
    parser.add_argument("--jastrow-count", type=int, default=8)
    parser.add_argument("--jastrow-layers", type=int, default=2)
    parser.add_argument("--jastrow-scale", type=float, default=1.0)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--seed", type=int, default=20260814)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_sparse_gjg_screen.json",
    )
    args = parser.parse_args()
    if args.shots <= 0 or args.jastrow_count <= 0 or args.jastrow_layers <= 0 or args.max_states <= 0:
        parser.error("shots, jastrow-count, jastrow-layers, and max-states must be positive")
    base = load_base()
    correlations = covariance_edges()
    spec = build_spec(
        base,
        correlations,
        "cross_spin",
        args.jastrow_count,
        layer=args.jastrow_layers,
        jastrow_scale=args.jastrow_scale,
        ordering="g_j_g",
    )
    h1e, eri, ecore = load_integrals()
    target_weights, target_mass = target_map()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    archive = output.with_suffix(".npz")
    output.parent.mkdir(parents=True, exist_ok=True)
    provenance = {
        "system": "2fe_2s_30e_20o",
        "backend": "exact_sparse_joint_determinant_state",
        "candidate": spec.manifest(),
        "max_states": int(args.max_states),
        "target_source": "results/qat_phase_b4_2fe2s/target_manifold.json",
        "reference_correlation_source": "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json",
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
    }
    try:
        rows, state_metrics = sample_sparse(spec, args.shots, args.seed, args.max_states)
    except RuntimeError as exc:
        payload = {
            "schema_version": 1,
            "status": "LOCAL_ZERO_HQC_SPARSE_CORRELATED_SAMPLER_RUNTIME_DIAGNOSTIC",
            **provenance,
            "raw_sample_archive": None,
            "failure": {"type": type(exc).__name__, "message": str(exc)},
            "interpretation": "The exact sparse state exceeded its explicit state-count bound before sampling. This is a simulator/runtime limitation; no energy, determinant sample, or sampler-quality claim is made.",
        }
        output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": payload["status"], "failure": payload["failure"], "output": str(output.relative_to(ROOT))}, indent=2))
        return 0
    result = analyze(spec, rows, target_weights, target_mass, h1e, eri, ecore)
    np.savez_compressed(archive, **{spec.candidate_id: rows.astype(np.uint8)})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_SPARSE_CORRELATED_SAMPLER_SCREEN",
        **provenance,
        "state_metrics": state_metrics,
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "result": result,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "state_metrics": state_metrics, "result": {"unique": result["unique_valid_determinants"], "K100": result["fixed_budget_variational"].get("100"), "K500": result["fixed_budget_variational"].get("500")}, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
