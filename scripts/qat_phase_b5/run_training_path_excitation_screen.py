"""Screen a training-path co-occurrence excitation sampler.

The public top-512 support is split prospectively: the first half designs the
excitation schedule, while the second half is held out only for validation.
Each training determinant is decomposed into a path of same- and mixed-spin
doubles from HF. Generator co-occurrence, rather than individual MP2 score,
selects the schedule. Measured samples alone define recovery.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NORB, apply_rotation, load_fcidump
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze, apply_same_spin_rotation

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/training_path_excitation_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [{"alpha": bits_to_int(row["alpha"]), "beta": bits_to_int(row["beta"]), "coefficient": float(row["coefficient"])} for row in csv.DictReader(handle)]


def target_path(row: dict) -> list[tuple[str | int, tuple[int, ...]]]:
    alpha, beta = int(row["alpha"]), int(row["beta"])
    alpha_holes = [i for i in range(15) if not (alpha & (1 << i))]
    alpha_particles = [a for a in range(15, NORB) if alpha & (1 << a)]
    beta_holes = [i for i in range(15) if not (beta & (1 << i))]
    beta_particles = [a for a in range(15, NORB) if beta & (1 << a)]
    if len(alpha_holes) != len(alpha_particles) or len(beta_holes) != len(beta_particles):
        raise ValueError("support row is outside the fixed particle sector")
    path: list[tuple[str | int, tuple[int, ...]]] = []
    mixed = min(len(alpha_holes), len(beta_holes))
    for index in range(mixed):
        path.append(("mixed", (alpha_holes[index], alpha_particles[index], beta_holes[index], beta_particles[index])))
    for start in range(mixed, len(alpha_holes), 2):
        if start + 1 < len(alpha_holes):
            path.append((0, (alpha_holes[start], alpha_holes[start + 1], alpha_particles[start], alpha_particles[start + 1])))
    for start in range(mixed, len(beta_holes), 2):
        if start + 1 < len(beta_holes):
            path.append((1, (beta_holes[start], beta_holes[start + 1], beta_particles[start], beta_particles[start + 1])))
    return path


def build_schedule(training: list[dict], generator_count: int) -> tuple[list[list[tuple[str | int, tuple[int, ...], float]]], dict]:
    scores: defaultdict[tuple[str | int, tuple[int, ...]], float] = defaultdict(float)
    depth_scores: defaultdict[int, defaultdict[tuple[str | int, tuple[int, ...]], float]] = defaultdict(lambda: defaultdict(float))
    paths = []
    for row in training:
        path = target_path(row)
        weight = float(row["coefficient"]) ** 2
        paths.append(path)
        for depth, key in enumerate(path):
            scores[key] += weight
            depth_scores[depth][key] += weight
    selected = [key for key, _ in sorted(scores.items(), key=lambda item: (-item[1], str(item[0])))[:generator_count]]
    selected_set = set(selected)
    max_score = max((scores[key] for key in selected), default=1.0)
    schedule: list[list[tuple[str | int, tuple[int, ...], float]]] = []
    used = set()
    for depth in sorted(depth_scores):
        layer = []
        for key, _ in sorted(depth_scores[depth].items(), key=lambda item: (-item[1], str(item[0]))):
            if key in selected_set and key not in used:
                layer.append((key[0], key[1], float(np.sqrt(scores[key] / max_score))))
                used.add(key)
        if layer:
            schedule.append(layer)
    return schedule, {"selected_generator_count": len(selected), "selected_generators": [[key[0], list(key[1]), float(scores[key])] for key in selected], "path_length_distribution": {str(length): sum(len(path) == length for path in paths) for length in sorted({len(path) for path in paths})}}


def sample(schedule, angle_scale, layers, shots, seed, max_states):
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for _ in range(int(layers)):
        for layer in schedule:
            for kind, generator, weight in layer:
                angle = float(angle_scale * weight)
                if kind == "mixed":
                    state = apply_rotation(state, generator, angle, max_states)
                else:
                    state = apply_same_spin_rotation(state, int(kind), generator, angle, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def heldout_hits(rows: np.ndarray, heldout: list[dict]) -> dict:
    observed = {(Determinant.from_sqd_convention(row).alpha, Determinant.from_sqd_convention(row).beta) for row in rows}
    target = {(int(row["alpha"]), int(row["beta"])) for row in heldout}
    return {"unique_hits": len(observed & target), "heldout_size": len(target), "hit_fraction": len(observed & target) / len(target) if target else 0.0}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-count", type=int, default=64)
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.generator_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.layers + args.angle_scales):
        parser.error("shots, generator count, layers, angle scales, and max-states must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    training, heldout = support_rows[: len(support_rows) // 2], support_rows[len(support_rows) // 2 :]
    schedule, schedule_meta = build_schedule(training, args.generator_count)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for layers in args.layers:
        for angle_scale in args.angle_scales:
            candidate_id = f"training_path_G{args.generator_count}_L{layers}_A{angle_scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "layers": int(layers), "angle_scale": float(angle_scale), "status": "COMPLETED"}
            try:
                samples, metrics = sample(schedule, float(angle_scale), int(layers), args.shots, 20260828 + ordinal, args.max_states)
                arrays[candidate_id] = samples
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
                row["heldout_validation"] = heldout_hits(samples, heldout)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_TRAINING_PATH_EXCITATION_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "first half designs generator co-occurrence; second half validation only"},
        "selection_policy": "co-occurring same/mixed-spin double paths decomposed from training support; no support determinant is appended",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_count": int(args.generator_count),
        "layers": [int(value) for value in args.layers],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "schedule": schedule_meta,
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout": row.get("heldout_validation"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
