"""Screen a Hamiltonian-coupling excitation-walk sampler locally.

The walk uses number-preserving same- and mixed-spin excitation rotations with
angles proportional to signed off-diagonal FCIDUMP couplings. It is a local
real-time/QDrift-style proposal diagnostic, not an imaginary-time energy
estimator: samples alone define the measured-support recovery space.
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

from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import apply_rotation, build_mp2_scores, load_fcidump
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze, apply_same_spin_rotation

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_excitation_walk_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def same_coupling_records(eri: np.ndarray, count: int) -> list[dict]:
    records = []
    for i in range(15):
        for j in range(i + 1, 15):
            for a in range(15, 20):
                for b in range(a + 1, 20):
                    coupling = float(eri[i, a, j, b] - eri[i, b, j, a])
                    if abs(coupling) > 1e-14:
                        records.append({"generator": [i, j, a, b], "coupling": coupling, "score": abs(coupling)})
    records.sort(key=lambda row: (-row["score"], row["generator"]))
    return records[:count]


def sample(mixed, same, time_scale, layers, shots, seed, max_states):
    from chemistry.budget_sqd.determinants import Determinant
    from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NORB
    state = {(HF, HF): 1.0 + 0.0j}
    max_mixed = max((abs(row["coupling"]) for row in mixed), default=1.0)
    max_same = max((abs(row["coupling"]) for row in same), default=1.0)
    schedule = []
    for row in mixed:
        schedule.append(("mixed", tuple(row["generator"]), float(time_scale * row["coupling"] / max_mixed)))
    for spin in (0, 1):
        for row in same:
            schedule.append((spin, tuple(row["generator"]), float(time_scale * row["coupling"] / max_same)))
    for _ in range(int(layers)):
        for kind, generator, angle in schedule:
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
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "schedule_gate_count": len(schedule) * int(layers)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--mixed-count", type=int, default=32)
    parser.add_argument("--same-count", type=int, default=16)
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--time-scales", nargs="+", type=float, default=[0.25, 0.50])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.mixed_count <= 0 or args.same_count <= 0 or args.max_states <= 0:
        parser.error("shots, counts, and max-states must be positive")
    if any(value <= 0 for value in args.layers + args.time_scales):
        parser.error("layers and time scales must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    mixed_records, _, _ = build_mp2_scores(h1e, eri)
    mixed = [{"generator": row["generator"], "coupling": row["coupling"]} for row in mixed_records[: args.mixed_count]]
    same = same_coupling_records(eri, args.same_count)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for layers in args.layers:
        for time_scale in args.time_scales:
            candidate_id = f"hamiltonian_excitation_walk_M{args.mixed_count}_S{args.same_count}_L{layers}_T{time_scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "mixed_count": args.mixed_count, "same_count_per_spin": args.same_count, "layers": int(layers), "time_scale": float(time_scale), "status": "COMPLETED"}
            try:
                samples, metrics = sample(mixed, same, float(time_scale), int(layers), args.shots, 20260827 + ordinal, args.max_states)
                arrays[candidate_id] = samples
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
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
        "status": "LOCAL_ZERO_HQC_HAMILTONIAN_EXCITATION_WALK_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "selection_policy": "canonical-FCIDUMP signed one- and two-body off-diagonal coupling-ranked same/mixed-spin excitation schedule",
        "parameter_policy": "rotation angles proportional to signed Hamiltonian coupling; no denominator or target-support coefficients",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "mixed_count": int(args.mixed_count),
        "same_count_per_spin": int(args.same_count),
        "layers": [int(value) for value in args.layers],
        "time_scales": [float(value) for value in args.time_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "mixed_generators": mixed,
        "same_generators": same,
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
