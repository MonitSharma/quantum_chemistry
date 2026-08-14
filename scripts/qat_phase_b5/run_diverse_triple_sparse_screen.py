"""Screen a diverse direct triple-excitation proposal locally.

The historical triple screen used the first perturbative records and produced
only 5--18 states because the leading generators shared the same identities.
This runner removes duplicate alpha-hole/particle, beta-hole/particle keys
before selecting a bounded 16/32-generator family.  It remains a zero-HQC
Hamiltonian-only diagnostic: no measured, public, or DMRG determinants enter
the proposal or recovery space.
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

from scripts.qat_phase_b5.run_hamiltonian_triple_sparse_screen import (
    analyze,
    build_triple_scores,
    load_fcidump,
    sample,
)

NORB = 20
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/diverse_triple_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diverse_records(records: list[dict], maximum: int) -> list[dict]:
    chosen: list[dict] = []
    seen: set[tuple[tuple[int, int], tuple[int, int], tuple[int, int]]] = set()
    for row in records:
        i, j, a, b, k, c = (int(value) for value in row["generator"])
        key = (tuple(sorted((i, j))), tuple(sorted((a, b))), (k, c))
        if key in seen:
            continue
        seen.add(key)
        chosen.append(row)
        if len(chosen) >= maximum:
            break
    return chosen


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=2000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[16, 32])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.20, 0.40])
    parser.add_argument("--max-states", type=int, default=200000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    ranked = build_triple_scores(h1e, eri)
    selected = diverse_records(ranked, max(args.generator_counts))
    if len(selected) < max(args.generator_counts):
        raise RuntimeError(f"only {len(selected)} diverse triple generators available")
    max_score = float(max(row["score"] for row in selected))
    rows_by_candidate: dict[str, np.ndarray] = {}
    results: list[dict] = []
    started_all = time.perf_counter()
    for count in args.generator_counts:
        chosen = selected[: int(count)]
        generators = [tuple(int(value) for value in row["generator"]) for row in chosen]
        normalized = [float(row["signed_score"] / max_score) for row in chosen]
        for scale in args.angle_scales:
            candidate_id = f"diverse_triple_sparse_J{count}_S{scale:g}"
            started = time.perf_counter()
            row = {
                "candidate_id": candidate_id,
                "generator_count": int(count),
                "angle_scale": float(scale),
                "generators": [list(generator) for generator in generators],
                "normalized_angles": [float(scale * value) for value in normalized],
            }
            try:
                samples, metrics = sample(
                    generators,
                    [float(scale * value) for value in normalized],
                    args.shots,
                    20260864 + len(results),
                    args.max_states,
                )
                rows_by_candidate[candidate_id] = samples
                row["status"] = "COMPLETED"
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DIVERSE_TRIPLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "selection_policy": "canonical-FCIDUMP perturbative triple scores with duplicate alpha/beta hole-particle identities removed; no public, DMRG, or measured support",
        "recovery_policy": "frequency-ranked measured support only; no classical determinant padding",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "ranked_diverse_generators": [
            {"generator": list(row["generator"]), "score": float(row["score"]), "signed_score": float(row["signed_score"])}
            for row in selected
        ],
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
