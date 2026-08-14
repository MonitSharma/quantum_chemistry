"""Screen repeated mixed-spin double-excitation layers with an exact sparse map.

This is the scalable local counterpart to the Pauli/CUDA-Q double-excitation
diagnostic. Generator identities are selected from the training half of the
held-out public support only; measured samples, not that support, define the
recovery space. Repeating the non-Gaussian layer tests whether one Trotter
pass was the support bottleneck.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    analyze,
    apply_rotation,
    load_fcidump,
)
from scripts.qat_phase_b5.run_target_double_excitation_screen import load_support, select_generators

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/repeated_double_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sample(generators: list[tuple[int, int, int, int]], angle: float, repetitions: int, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for _ in range(int(repetitions)):
        for generator in generators:
            state = apply_rotation(state, generator, float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices],
        dtype=bool,
    )
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def generator_scores(training_rows: list[dict], generators: list[tuple[int, int, int, int]]) -> list[float]:
    scores = {tuple(generator): 0.0 for generator in generators}
    for row in training_rows:
        weight = float(row["coefficient"]) ** 2
        alpha = int(row["alpha"])
        beta = int(row["beta"])
        alpha_holes = [i for i in range(15) if not (alpha & (1 << i))]
        alpha_particles = [a for a in range(15, NORB) if alpha & (1 << a)]
        beta_holes = [j for j in range(15) if not (beta & (1 << j))]
        beta_particles = [b for b in range(15, NORB) if beta & (1 << b)]
        for i in alpha_holes:
            for a in alpha_particles:
                for j in beta_holes:
                    for b in beta_particles:
                        key = (i, a, j, b)
                        if key in scores:
                            scores[key] += weight
    maximum = max(scores.values(), default=0.0)
    if maximum <= 0.0:
        return [1.0] * len(generators)
    return [float(scores[tuple(generator)] / maximum) for generator in generators]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--repetitions", nargs="+", type=int, default=[2, 3, 4])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--angle-policy", choices=("uniform", "coefficient_weighted"), default="uniform")
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0:
        parser.error("shots and max-states must be positive")
    if any(value <= 0 for value in args.generator_counts + args.repetitions + args.angle_scales):
        parser.error("all counts, repetitions, and angle scales must be positive")

    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support = args.support if args.support.is_absolute() else ROOT / args.support
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    training_rows = support_rows[:256]
    rows_by_candidate: dict[str, np.ndarray] = {}
    results: list[dict] = []
    started_all = time.perf_counter()
    for generator_count in args.generator_counts:
        generators = [tuple(value) for value in select_generators(training_rows, int(generator_count))]
        score_weights = generator_scores(training_rows, generators)
        for repetitions in args.repetitions:
            for angle_scale in args.angle_scales:
                candidate_id = f"repeated_double_sparse_J{generator_count}_R{repetitions}_S{angle_scale:g}"
                started = time.perf_counter()
                record = {
                    "candidate_id": candidate_id,
                    "generator_count": int(generator_count),
                    "repetitions": int(repetitions),
                    "angle_scale": float(angle_scale),
                    "generators": [list(generator) for generator in generators],
                    "status": "COMPLETED",
                }
                try:
                    if args.angle_policy == "coefficient_weighted":
                        state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
                        for _ in range(int(repetitions)):
                            for generator, weight in zip(generators, score_weights):
                                state = apply_rotation(state, generator, float(angle_scale * weight), args.max_states)
                        keys = list(state)
                        probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
                        norm = float(probabilities.sum())
                        if not np.isfinite(norm) or norm <= 0.0:
                            raise RuntimeError("sparse state has no finite probability mass")
                        probabilities /= norm
                        rng = np.random.default_rng(20260823 + len(results))
                        indices = rng.choice(len(keys), size=int(args.shots), replace=True, p=probabilities)
                        rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
                        state_metrics = {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}
                    else:
                        rows, state_metrics = sample(generators, float(angle_scale), int(repetitions), args.shots, 20260823 + len(results), args.max_states)
                    rows_by_candidate[candidate_id] = rows
                    record["state_metrics"] = state_metrics
                    record["analysis"] = analyze(rows, h1e, eri, ecore)
                except Exception as exc:
                    record["status"] = "RUNTIME_OR_STATE_LIMIT"
                    record["error"] = f"{type(exc).__name__}: {exc}"
                record["wall_time_s"] = time.perf_counter() - started
                results.append(record)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_REPEATED_NON_GAUSSIAN_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "split": {"training_rows": 256, "heldout_rows": 256, "split_policy": "published row order; training half selects generator identities only"},
        "selection_policy": "mixed-spin double generators selected from training-half support transitions; no public determinant is appended to samples or recovery",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "repetitions": [int(value) for value in args.repetitions],
        "angle_scales": [float(value) for value in args.angle_scales],
        "angle_policy": args.angle_policy,
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector fermionic double rotations",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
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
                "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500"),
            }
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
