"""Screen a Dice-derived complete double-transition sampler locally.

The training half of the exported Dice top-10,000 table contributes all
admissible single mixed-spin and same-spin double transitions for each
determinant, rather than one arbitrary HF-to-determinant path.  The alternating
rows are held out for transfer validation.  No public determinant is inserted
into the measured samples or recovery basis.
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
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NORB,
    apply_rotation,
    load_fcidump,
)
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import (
    analyze,
    apply_same_spin_rotation,
)

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE_CIRCUITS = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_complete_transition_screen.json"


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
            alpha_key = "alpha_bits" if "alpha_bits" in row else "alpha"
            beta_key = "beta_bits" if "beta_bits" in row else "beta"
            rows.append({
                "alpha": bits_to_int(row[alpha_key]),
                "beta": bits_to_int(row[beta_key]),
                "coefficient": float(row["coefficient"]),
            })
    if not rows:
        raise ValueError("Dice support has no rows")
    return rows


def transition_generators(row: dict) -> list[tuple[str | int, tuple[int, ...]]]:
    alpha, beta = int(row["alpha"]), int(row["beta"])
    alpha_holes = [i for i in range(15) if not (alpha & (1 << i))]
    alpha_particles = [a for a in range(15, NORB) if alpha & (1 << a)]
    beta_holes = [i for i in range(15) if not (beta & (1 << i))]
    beta_particles = [a for a in range(15, NORB) if beta & (1 << a)]
    output: list[tuple[str | int, tuple[int, ...]]] = []
    for hole_a, particle_a in zip(alpha_holes, alpha_particles):
        for hole_b, particle_b in zip(beta_holes, beta_particles):
            output.append(("mixed", (hole_a, particle_a, hole_b, particle_b)))
    for spin, holes, particles in (
        (0, alpha_holes, alpha_particles),
        (1, beta_holes, beta_particles),
    ):
        for hole_pair in combinations(holes, 2):
            for particle_pair in combinations(particles, 2):
                output.append((spin, (*hole_pair, *particle_pair)))
    return output


def build_scores(training: list[dict], family: str) -> tuple[list[dict], dict]:
    signed: defaultdict[tuple[str | int, tuple[int, ...]], float] = defaultdict(float)
    absolute: defaultdict[tuple[str | int, tuple[int, ...]], float] = defaultdict(float)
    occurrence = 0
    for row in training:
        generators = transition_generators(row)
        if family == "mixed":
            generators = [item for item in generators if item[0] == "mixed"]
        elif family == "same_spin":
            generators = [item for item in generators if item[0] != "mixed"]
        if not generators:
            continue
        coefficient = float(row["coefficient"])
        weight = coefficient * coefficient / len(generators)
        signed_weight = coefficient * abs(coefficient) / len(generators)
        for key in generators:
            absolute[key] += weight
            signed[key] += signed_weight
            occurrence += 1
    ordered = sorted(absolute, key=lambda key: (-absolute[key], str(key)))
    records = [
        {
            "kind": key[0],
            "generator": list(key[1]),
            "absolute_score": float(absolute[key]),
            "signed_score": float(signed[key]),
        }
        for key in ordered
    ]
    return records, {
        "training_rows": len(training),
        "generator_occurrences": occurrence,
        "unique_generators": len(records),
        "selection": "all admissible double transitions per training determinant; coefficient-squared mass divided by transitions per determinant",
    }


def load_givens_scaffold(count: int) -> tuple[list[tuple[int, int]], list[float]]:
    payload = json.loads(BASE_CIRCUITS.read_text(encoding="utf-8"))
    candidate = next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")
    edges = [tuple(int(x) for x in edge) for edge in candidate["graph_edges"]]
    angles = [float(x) for x in candidate["parameters"]]
    return edges[:count], angles[:count]


def sample(records: list[dict], generator_count: int, angle_scale: float, layers: int, family: str, shots: int, seed: int, max_states: int, givens_scaffold: tuple[list[tuple[int, int]], list[float]] | None = None) -> tuple[np.ndarray, dict]:
    selected = records[:generator_count]
    max_score = max((abs(float(row["signed_score"])) for row in selected), default=1.0)
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    schedule: list[tuple[str | int, tuple[int, ...], float]] = []
    for row in selected:
        schedule.append((row["kind"], tuple(int(x) for x in row["generator"]), float(angle_scale * row["signed_score"] / max_score)))
    started = time.perf_counter()
    if givens_scaffold is not None:
        g_edges, g_angles = givens_scaffold
        for edge, angle in zip(g_edges, g_angles):
            state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    for _ in range(layers):
        for kind, generator, angle in schedule:
            if kind == "mixed":
                state = apply_rotation(state, generator, angle, max_states)
            else:
                state = apply_same_spin_rotation(state, int(kind), generator, angle, max_states)
    if givens_scaffold is not None:
        g_edges, g_angles = givens_scaffold
        for edge, angle in zip(reversed(g_edges), reversed(g_angles)):
            state = apply_givens(state, int(edge[0]), int(edge[1]), -float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "schedule_gate_count": len(schedule) * layers,
        "wall_time_s": float(time.perf_counter() - started),
    }


def heldout_hits(rows: np.ndarray, heldout: list[dict]) -> dict:
    observed = {(Determinant.from_sqd_convention(row).alpha, Determinant.from_sqd_convention(row).beta) for row in rows}
    target = {(int(row["alpha"]), int(row["beta"])) for row in heldout}
    return {
        "unique_hits": len(observed & target),
        "heldout_size": len(target),
        "hit_fraction": len(observed & target) / len(target) if target else 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--family", choices=("mixed", "same_spin", "all"), default="mixed")
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[16, 32, 64])
    parser.add_argument("--layers", nargs="+", type=int, default=[1])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--givens-scaffold", action="store_true", help="wrap the Dice double schedule in the frozen generation-2 Givens scaffold")
    parser.add_argument("--givens-count", type=int, default=38, help="number of leading frozen generation-2 Givens edges when the scaffold is enabled")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.givens_count <= 0 or any(value <= 0 for value in args.generator_counts + args.layers) or any(value <= 0 for value in args.angle_scales):
        parser.error("all counts, layers, scales, shots, and max-states must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support_rows = load_support(support)
    training, heldout = support_rows[0::2], support_rows[1::2]
    records, score_meta = build_scores(training, args.family)
    givens_scaffold = load_givens_scaffold(args.givens_count) if args.givens_scaffold else None
    h1e, eri, ecore = load_fcidump(fcidump)
    results, arrays = [], {}
    ordinal = 0
    started_all = time.perf_counter()
    for generator_count in args.generator_counts:
        if generator_count > len(records):
            raise ValueError(f"generator-count {generator_count} exceeds {len(records)} available records")
        for layers in args.layers:
            for angle_scale in args.angle_scales:
                scaffold_suffix = "_Gscaffold" if args.givens_scaffold else ""
                candidate_id = f"dice_complete_{args.family}_G{generator_count}_L{layers}_A{angle_scale:g}{scaffold_suffix}"
                row = {"candidate_id": candidate_id, "generator_count": int(generator_count), "layers": int(layers), "angle_scale": float(angle_scale), "status": "COMPLETED"}
                started = time.perf_counter()
                try:
                    samples, metrics = sample(records, int(generator_count), float(angle_scale), int(layers), args.family, args.shots, 20261001 + ordinal, args.max_states, givens_scaffold)
                    arrays[candidate_id] = samples
                    row["state_metrics"] = metrics
                    row["analysis"] = analyze(samples, h1e, eri, ecore)
                    row["heldout_validation"] = heldout_hits(samples, heldout)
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
        "status": "LOCAL_ZERO_HQC_DICE_COMPLETE_TRANSITION_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "alternating ranked Dice rows; training designs the transition graph and heldout validates transfer"},
        "family": args.family,
        "givens_scaffold": bool(args.givens_scaffold),
        "givens_count": int(args.givens_count) if args.givens_scaffold else 0,
        "givens_scaffold_source": str(BASE_CIRCUITS.relative_to(ROOT)) if args.givens_scaffold else None,
        "score_metadata": score_meta,
        "selection_policy": "complete admissible same-/mixed-spin double-transition graph from Dice training rows, optionally wrapped in the frozen generation-2 Givens scaffold; public determinants are not appended",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "layers": [int(value) for value in args.layers],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "ranked_generators": records,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started_all),
    }
    output = output.resolve()
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "summary": [
            {"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout": row.get("heldout_validation"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
