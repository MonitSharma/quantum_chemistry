"""Prospective BUDGET-SQD screen guided by exported Dice structure.

Dice determinants and coefficients are used only to design a frozen
training-half excitation schedule.  The exact sparse circuit starts from HF,
and all recovery inputs are measured samples.  The parity split by ranked
Dice row is frozen here so the lower-ranked half is a validation stratum.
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
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import load_fcidump
from scripts.qat_phase_b5.run_training_path_excitation_screen import (
    build_schedule,
    heldout_hits,
    sample,
    target_path,
)
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = []
        for row in csv.DictReader(handle):
            if "alpha_bits" in row:
                alpha = bits_to_int(row["alpha_bits"])
                beta = bits_to_int(row["beta_bits"])
            else:
                alpha = bits_to_int(row["alpha"])
                beta = bits_to_int(row["beta"])
            rows.append({"alpha": alpha, "beta": beta, "coefficient": float(row["coefficient"])})
    if not rows:
        raise ValueError("Dice support file has no rows")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[64, 128])
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.05, 0.10, 0.15])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.layers) or any(value <= 0 for value in args.angle_scales):
        parser.error("all counts, layers, scales, shots, and max-states must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    rows = load_support(support)
    # Alternating ranked rows makes both strata span the full exported rank range.
    training = rows[0::2]
    heldout = rows[1::2]
    h1e, eri, ecore = load_fcidump(fcidump)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for generator_count in args.generator_counts:
        schedule, schedule_meta = build_schedule(training, int(generator_count))
        for layers in args.layers:
            for angle_scale in args.angle_scales:
                candidate_id = f"dice_path_G{generator_count}_L{layers}_A{angle_scale:g}"
                started = time.perf_counter()
                row = {
                    "candidate_id": candidate_id,
                    "generator_count": int(generator_count),
                    "layers": int(layers),
                    "angle_scale": float(angle_scale),
                    "status": "COMPLETED",
                }
                try:
                    samples, metrics = sample(schedule, float(angle_scale), int(layers), args.shots, 20260915 + ordinal, args.max_states)
                    arrays[candidate_id] = samples
                    row["state_metrics"] = metrics
                    row["analysis"] = analyze(samples, h1e, eri, ecore)
                    row["heldout_validation"] = heldout_hits(samples, heldout)
                except Exception as exc:
                    row["status"] = "RUNTIME_OR_STATE_LIMIT"
                    row["error"] = f"{type(exc).__name__}: {exc}"
                row["schedule"] = schedule_meta
                row["wall_time_s"] = time.perf_counter() - started
                results.append(row)
                ordinal += 1
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_GUIDED_TRAINING_PATH_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "alternating ranked Dice rows; training defines the excitation schedule and heldout validates transfer"},
        "selection_policy": "co-occurring same/mixed-spin excitation paths decomposed from Dice training support; no Dice determinant is appended to sampled support or recovery",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "layers": [int(value) for value in args.layers],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout": row.get("heldout_validation"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
