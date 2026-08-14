"""Screen Dice-derived transition edges with a frozen prospective split.

The top-ranked Dice export is used only to rank excitation generators.  A
bounded prefix is split by alternating rank, with the odd rows held out.  No
Dice determinant is inserted into the sparse state, samples, or recovery.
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
from scripts.qat_phase_b5.run_reference_edge_excitation_screen import (
    apply_schedule,
    build_schedule,
    heldout_hits,
    sample,
)
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze
from scripts.qat_phase_b5.run_training_path_excitation_screen import build_schedule as build_bridge_schedule

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_reference_edge_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path, row_limit: int) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = []
        for row in csv.DictReader(handle):
            if "alpha_bits" in row:
                alpha, beta = bits_to_int(row["alpha_bits"]), bits_to_int(row["beta_bits"])
            else:
                alpha, beta = bits_to_int(row["alpha"]), bits_to_int(row["beta"])
            rows.append({"alpha": alpha, "beta": beta, "coefficient": float(row["coefficient"])})
            if len(rows) >= row_limit:
                break
    if len(rows) < 4 or len(rows) % 2:
        raise ValueError("row limit must yield at least four even-numbered support rows")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--row-limit", type=int, default=4000)
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--edge-counts", nargs="+", type=int, default=[32, 64])
    parser.add_argument("--bridge-count", type=int, default=64)
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--scales", nargs="+", type=float, default=[0.10])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.row_limit <= 0 or args.shots <= 0 or args.bridge_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.edge_counts + args.layers + args.scales):
        parser.error("all counts, layers, scales, shots, and max-states must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    rows = load_support(support, args.row_limit)
    training, heldout = rows[0::2], rows[1::2]
    h1e, eri, ecore = load_fcidump(fcidump)
    bridge_layers, bridge_meta = build_bridge_schedule(training, args.bridge_count)
    bridge_schedule = [(kind, generator, weight) for layer in bridge_layers for kind, generator, weight in layer]
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for edge_count in args.edge_counts:
        edge_schedule, edge_meta = build_schedule(training, eri, int(edge_count))
        for layers in args.layers:
            for scale in args.scales:
                candidate_id = f"dice_edge_E{edge_count}_L{layers}_S{scale:g}"
                started = time.perf_counter()
                row = {"candidate_id": candidate_id, "edge_count": int(edge_count), "layers": int(layers), "scale": float(scale), "status": "COMPLETED"}
                try:
                    samples, metrics = sample(bridge_schedule, edge_schedule, float(scale), int(layers), args.shots, 20260916 + ordinal, args.max_states)
                    arrays[candidate_id] = samples
                    row["state_metrics"] = metrics
                    row["analysis"] = analyze(samples, h1e, eri, ecore)
                    row["heldout_validation"] = heldout_hits(samples, heldout)
                except Exception as exc:
                    row["status"] = "RUNTIME_OR_STATE_LIMIT"
                    row["error"] = f"{type(exc).__name__}: {exc}"
                row["schedule"] = {"bridge": bridge_meta, "edge": edge_meta}
                row["wall_time_s"] = time.perf_counter() - started
                results.append(row)
                ordinal += 1
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_GUIDED_REFERENCE_EDGE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"input_rows": len(rows), "training_rows": len(training), "heldout_rows": len(heldout), "policy": "alternating ranked Dice rows; training defines bridge and transition edges; heldout validates transfer"},
        "selection_policy": "HF bridge followed by double-excitation edges aggregated from training determinant coefficient products times absolute canonical FCIDUMP coupling; no Dice determinant appended",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "row_limit": int(args.row_limit),
        "edge_counts": [int(value) for value in args.edge_counts],
        "bridge_count": int(args.bridge_count),
        "layers": [int(value) for value in args.layers],
        "scales": [float(value) for value in args.scales],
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
