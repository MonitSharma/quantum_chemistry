"""Screen shared-angle spin-adapted spatial double groups locally.

Each spatial excitation group couples the corresponding mixed-spin pair and,
when available, the alpha-alpha and beta-beta doubles using one shared
angle.  This is distinct from the prior spin-complete screen, which applied
independently scored rotations to each spin channel.  Selection uses only
canonical FCIDUMP amplitudes; no target determinant or measured output is
inserted.
"""
from __future__ import annotations

import argparse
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_rotation,
    build_mp2_scores,
    load_fcidump,
)
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import (
    apply_same_spin_rotation,
    build_same_scores,
)

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/spin_adapted_double_group_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def group_key(generator: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    i, a, j, b = generator
    return min(i, j), max(i, j), min(a, b), max(a, b)


def build_groups(mixed_records: list[dict], same_records: list[dict], count: int) -> list[dict]:
    mixed_by_group: dict[tuple[int, int, int, int], list[dict]] = defaultdict(list)
    same_by_group = {tuple(int(value) for value in row["generator"]): row for row in same_records}
    for row in mixed_records:
        generator = tuple(int(value) for value in row["generator"])
        mixed_by_group[group_key(generator)].append(row)
    groups = []
    for key, rows in mixed_by_group.items():
        i, j, a, b = key
        mixed = []
        seen = set()
        for row in sorted(rows, key=lambda item: (-abs(float(item["mp2_amplitude"])), item["generator"])):
            generator = tuple(int(value) for value in row["generator"])
            if generator not in seen:
                mixed.append(row)
                seen.add(generator)
        same = same_by_group.get((i, j, a, b))
        score = max(abs(float(row["mp2_amplitude"])) for row in mixed)
        if same is not None:
            score = max(score, abs(float(same["amplitude"])))
        groups.append({"spatial_group": [i, j, a, b], "mixed": mixed, "same": same, "score": score})
    groups.sort(key=lambda row: (-float(row["score"]), row["spatial_group"]))
    return groups[:count]


def sample(groups: list[dict], angle_scale: float, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    maximum = max(max(float(group["score"]) for group in groups), 1e-12)
    schedule = []
    for group in groups:
        theta = float(angle_scale * float(group["score"]) / maximum)
        i, j, a, b = (int(value) for value in group["spatial_group"])
        mixed_generators = [tuple(int(value) for value in row["generator"]) for row in group["mixed"]]
        for generator in mixed_generators:
            state = apply_rotation(state, generator, theta, max_states)
        # Apply the complementary alpha/beta channel with the same angle when
        # it is not already represented by the scored mixed records.
        complement = (j, b, i, a)
        if complement not in mixed_generators:
            state = apply_rotation(state, complement, theta, max_states)
        same = group["same"]
        if same is not None:
            same_generator = tuple(int(value) for value in same["generator"])
            for spin in (0, 1):
                state = apply_same_spin_rotation(state, spin, same_generator, theta, max_states)
        schedule.append({"spatial_group": [i, j, a, b], "theta": theta, "mixed_generators": [list(generator) for generator in mixed_generators], "same_generator": None if same is None else list(same["generator"])})
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "schedule": schedule}


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"shots": len(rows), "valid_shots": len(valid), "particle_sector_valid_rate": len(valid) / len(rows) if len(rows) else 0.0, "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--group-counts", nargs="+", type=int, default=[4, 8, 16])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.group_counts + args.angle_scales):
        parser.error("shots, group counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    mixed_records, eps, _ = build_mp2_scores(h1e, eri)
    same_records = build_same_scores(eri, eps)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for group_count in args.group_counts:
        groups = build_groups(mixed_records, same_records, int(group_count))
        if len(groups) < group_count:
            raise RuntimeError(f"only {len(groups)} spatial groups available for requested {group_count}")
        for scale in args.angle_scales:
            candidate_id = f"spin_adapted_double_groups_G{group_count}_S{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "group_count": int(group_count), "angle_scale": float(scale), "status": "COMPLETED", "groups": [{"spatial_group": group["spatial_group"], "score": float(group["score"]), "mixed_generators": [list(item["generator"]) for item in group["mixed"]], "same_generator": None if group["same"] is None else list(group["same"]["generator"])} for group in groups]}
            try:
                samples, metrics = sample(groups, float(scale), args.shots, 20261090 + ordinal, args.max_states)
                arrays[candidate_id] = samples
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
            print(json.dumps({"candidate_id": candidate_id, "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_SPIN_ADAPTED_DOUBLE_GROUP_SCREEN", "system": "2fe_2s_30e_20o", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "selection_policy": "shared-angle spatial double groups from canonical-FCIDUMP MP2 mixed-spin and same-spin amplitudes; no public or measured support", "operator_definition": "shared-angle mixed alpha-beta complement plus matched alpha-alpha and beta-beta double rotations per spatial group", "shots_per_candidate": int(args.shots), "group_counts": [int(value) for value in args.group_counts], "angle_scales": [float(value) for value in args.angle_scales], "max_states": int(args.max_states), "backend": "exact sparse fixed-sector determinant rotation", "raw_sample_archive": str(archive.relative_to(ROOT)), "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "results": results, "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
