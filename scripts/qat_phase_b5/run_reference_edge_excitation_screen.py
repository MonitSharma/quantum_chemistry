"""Screen coefficient-weighted reference-transition excitation schedules.

The independent 512-determinant reference is split before schedule construction.
Only the training half is used to aggregate double-excitation transitions; the
held-out half is reported as a prospective transfer check.  The sampled
determinants, not the reference support, define the recovery input.

This is a zero-HQC local diagnostic.  It tests a different schedule from the
global HF-path sampler: selected excitation generators are edges between
important training determinants, ranked by coefficient product and Hamiltonian
coupling.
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
from scripts.qat_phase_b5.run_training_path_excitation_screen import build_schedule as build_training_schedule

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/reference_edge_excitation_screen.json"
NOCC = 15


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            {
                "alpha": bits_to_int(row["alpha"]),
                "beta": bits_to_int(row["beta"]),
                "coefficient": float(row["coefficient"]),
            }
            for row in csv.DictReader(handle)
        ]


def transition_key(left: dict, right: dict) -> tuple[str, tuple[int, ...]] | None:
    """Return the double generator mapping left to right, if applicable."""
    alpha_holes = int(left["alpha"] & ~right["alpha"]).bit_count()
    alpha_particles = int(right["alpha"] & ~left["alpha"]).bit_count()
    beta_holes = int(left["beta"] & ~right["beta"]).bit_count()
    beta_particles = int(right["beta"] & ~left["beta"]).bit_count()
    if alpha_holes != alpha_particles or beta_holes != beta_particles:
        return None
    alpha_h = [i for i in range(NORB) if (left["alpha"] & (1 << i)) and not (right["alpha"] & (1 << i))]
    alpha_p = [i for i in range(NORB) if (right["alpha"] & (1 << i)) and not (left["alpha"] & (1 << i))]
    beta_h = [i for i in range(NORB) if (left["beta"] & (1 << i)) and not (right["beta"] & (1 << i))]
    beta_p = [i for i in range(NORB) if (right["beta"] & (1 << i)) and not (left["beta"] & (1 << i))]
    if alpha_holes == beta_holes == 1:
        return "mixed", (alpha_h[0], alpha_p[0], beta_h[0], beta_p[0])
    if alpha_holes == 2 and beta_holes == 0:
        return "same_alpha", (alpha_h[0], alpha_h[1], alpha_p[0], alpha_p[1])
    if beta_holes == 2 and alpha_holes == 0:
        return "same_beta", (beta_h[0], beta_h[1], beta_p[0], beta_p[1])
    return None


def edge_coupling(kind: str, generator: tuple[int, ...], eri: np.ndarray) -> float:
    if kind == "mixed":
        i, a, j, b = generator
        return float(2.0 * eri[i, a, j, b] - eri[i, b, j, a])
    i, j, a, b = generator
    return float(eri[i, a, j, b] - eri[i, b, j, a])


def build_schedule(training: list[dict], eri: np.ndarray, edge_count: int) -> tuple[list[tuple[str, tuple[int, ...], float]], dict]:
    aggregate: defaultdict[tuple[str, tuple[int, ...]], dict] = defaultdict(lambda: {"score": 0.0, "signed": 0.0, "pairs": 0})
    for index, left in enumerate(training):
        for right in training[index + 1 :]:
            transition = transition_key(left, right)
            if transition is None:
                continue
            kind, generator = transition
            coupling = edge_coupling(kind, generator, eri)
            product = float(left["coefficient"] * right["coefficient"])
            record = aggregate[(kind, generator)]
            record["score"] += abs(product) * abs(coupling)
            record["signed"] += product * coupling
            record["pairs"] += 1
    ranked = sorted(aggregate.items(), key=lambda item: (-item[1]["score"], item[0]))
    selected = ranked[: int(edge_count)]
    maximum = max((float(value["score"]) for _, value in selected), default=1.0)
    schedule = []
    metadata = []
    for (kind, generator), value in selected:
        normalized = float(value["signed"] / maximum)
        schedule.append((kind, generator, normalized))
        metadata.append({"kind": kind, "generator": list(generator), "score": float(value["score"]), "signed": float(value["signed"]), "pairs": int(value["pairs"]), "normalized_angle": normalized})
    return schedule, {"candidate_edge_count": len(schedule), "candidate_edges": metadata, "all_transition_generators": len(ranked)}


def apply_schedule(state, schedule, scale: float, max_states: int):
    for kind, generator, normalized in schedule:
        angle = float(scale * normalized)
        if kind == "mixed":
            state = apply_rotation(state, generator, angle, max_states)
        else:
            state = apply_same_spin_rotation(state, 0 if kind == "same_alpha" else 1, generator, angle, max_states)
    return state


def sample(bridge_schedule, edge_schedule, scale: float, layers: int, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for _ in range(int(layers)):
        state = apply_schedule(state, bridge_schedule, scale, max_states)
        state = apply_schedule(state, edge_schedule, scale, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "schedule_gate_count": (len(bridge_schedule) + len(edge_schedule)) * int(layers)}


def heldout_hits(rows: np.ndarray, heldout: list[dict]) -> dict:
    observed = {(Determinant.from_sqd_convention(row).alpha, Determinant.from_sqd_convention(row).beta) for row in rows}
    target = {(int(row["alpha"]), int(row["beta"])) for row in heldout}
    hits = observed & target
    return {"unique_hits": len(hits), "heldout_size": len(target), "hit_fraction": len(hits) / len(target) if target else 0.0}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=10000)
    parser.add_argument("--edge-counts", nargs="+", type=int, default=[32, 64])
    parser.add_argument("--bridge-count", type=int, default=64)
    parser.add_argument("--layers", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.bridge_count <= 0 or any(value <= 0 for value in args.edge_counts + args.layers) or any(value <= 0 for value in args.scales):
        parser.error("all counts, layers, scales, and max-states must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    training, heldout = support_rows[: len(support_rows) // 2], support_rows[len(support_rows) // 2 :]
    bridge_layers, bridge_meta = build_training_schedule(training, int(args.bridge_count))
    bridge_schedule = [(kind, generator, weight) for layer in bridge_layers for kind, generator, weight in layer]
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for edge_count in args.edge_counts:
        edge_schedule, schedule_meta = build_schedule(training, eri, int(edge_count))
        for layers in args.layers:
            for scale in args.scales:
                candidate_id = f"reference_edge_E{edge_count}_L{layers}_S{scale:g}"
                started = time.perf_counter()
                row = {"candidate_id": candidate_id, "edge_count": int(edge_count), "layers": int(layers), "scale": float(scale), "status": "COMPLETED"}
                try:
                    samples, metrics = sample(bridge_schedule, edge_schedule, float(scale), int(layers), args.shots, 20260901 + ordinal, args.max_states)
                    arrays[candidate_id] = samples
                    row["state_metrics"] = metrics
                    row["analysis"] = analyze(samples, h1e, eri, ecore)
                    row["heldout_validation"] = heldout_hits(samples, heldout)
                    row["schedule"] = {"bridge": bridge_meta, "edge": schedule_meta}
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
        "status": "LOCAL_ZERO_HQC_REFERENCE_EDGE_EXCITATION_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "first half builds coefficient-weighted transition schedule; second half validates transfer only"},
        "selection_policy": "HF bridge from training-half excitation paths followed by double-excitation edges aggregated from training determinant coefficient products times absolute FCIDUMP coupling; no support determinant appended",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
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
