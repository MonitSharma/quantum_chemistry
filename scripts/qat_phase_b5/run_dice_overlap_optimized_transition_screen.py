"""Fit a shallow number-preserving transition circuit to Dice training amplitudes.

The exported Dice rows are split alternately.  Only the training half is used
as an optimization objective; the held-out half is used for transfer checks,
and measured samples alone enter the SQD analysis/recovery.  This is a
zero-HQC design diagnostic, not an oracle-padded recovery calculation.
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
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_dice_complete_transition_screen import (
    build_scores,
    load_givens_scaffold,
    load_support,
    heldout_hits,
)
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NORB, apply_rotation, load_fcidump
from scripts.qat_phase_b5.run_spin_complete_double_sparse_screen import analyze, apply_same_spin_rotation

DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_overlap_optimized_transition_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def state_from_angles(records: list[dict], angles: np.ndarray, family: str, max_states: int, givens: tuple[list[tuple[int, int]], list[float]] | None, close_givens: bool) -> dict[tuple[int, int], complex]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    if givens is not None:
        for edge, angle in zip(*givens):
            state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    for record, angle in zip(records, angles):
        generator = tuple(int(x) for x in record["generator"])
        if record["kind"] == "mixed":
            state = apply_rotation(state, generator, float(angle), max_states)
        else:
            state = apply_same_spin_rotation(state, int(record["kind"]), generator, float(angle), max_states)
    if givens is not None:
        edges, values = givens
        if close_givens:
            for edge, angle in zip(reversed(edges), reversed(values)):
                state = apply_givens(state, int(edge[0]), int(edge[1]), -float(angle), max_states)
    return state


def objective_factory(records: list[dict], target: dict[tuple[int, int], float], family: str, max_states: int, givens, close_givens: bool):
    target_norm = float(np.sqrt(sum(value * value for value in target.values())))
    def objective(angles: np.ndarray) -> float:
        try:
            state = state_from_angles(records, angles, family, max_states, givens, close_givens)
        except RuntimeError:
            return 1.0
        overlap = sum(float(value) * state.get(key, 0.0j) for key, value in target.items())
        return float(1.0 - (abs(overlap) / target_norm) ** 2) if target_norm > 0.0 else 1.0
    return objective, target_norm


def sample_state(state: dict[tuple[int, int], complex], shots: int, seed: int) -> tuple[np.ndarray, dict]:
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("optimized state has invalid norm")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[i][0], beta=keys[i][1]).to_sqd_convention(NORB) for i in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--family", choices=("mixed", "same_spin", "all"), default="all")
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[16, 32])
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--maxiter", type=int, default=60)
    parser.add_argument("--angle-bound", type=float, default=1.5)
    parser.add_argument("--max-seconds", type=float, default=0.0, help="per-candidate optimizer wall bound; zero means no additional bound")
    parser.add_argument("--givens-count", type=int, default=0, help="leading frozen generation-2 Givens edges; zero disables the scaffold")
    parser.add_argument("--givens-one-sided", action="store_true", help="apply only the leading Givens layer; omit its inverse closure for a bounded reachability diagnostic")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.maxiter <= 0 or args.angle_bound <= 0 or args.max_seconds < 0 or args.givens_count < 0 or any(value <= 0 for value in args.generator_counts):
        parser.error("shots, max-states, maxiter, angle-bound, and generator counts must be positive")
    support = args.support if args.support.is_absolute() else ROOT / args.support
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    rows = load_support(support)
    training, heldout = rows[0::2], rows[1::2]
    ranked, score_meta = build_scores(training, args.family)
    h1e, eri, ecore = load_fcidump(fcidump)
    givens = load_givens_scaffold(args.givens_count) if args.givens_count else None
    results, arrays = [], {}
    for ordinal, generator_count in enumerate(args.generator_counts):
        records = ranked[:generator_count]
        max_score = max((abs(float(row["signed_score"])) for row in records), default=1.0)
        initial = np.asarray([0.30 * float(row["signed_score"]) / max_score for row in records], dtype=float)
        target = {(int(row["alpha"]), int(row["beta"])): float(row["coefficient"]) for row in training}
        close_givens = not args.givens_one_sided
        objective, target_norm = objective_factory(records, target, args.family, args.max_states, givens, close_givens)
        started = time.perf_counter()
        candidate_id = f"dice_overlap_optimized_{args.family}_G{generator_count}_Givens{args.givens_count}"
        deadline = time.perf_counter() + args.max_seconds if args.max_seconds > 0 else None
        def bounded_objective(values):
            if deadline is not None and time.perf_counter() >= deadline:
                raise RuntimeError(f"optimizer exceeded max_seconds={args.max_seconds:g}")
            return objective(values)
        try:
            optimized = minimize(
                bounded_objective,
                initial,
                method="Powell",
                bounds=[(-args.angle_bound, args.angle_bound)] * len(initial),
                options={"maxiter": int(args.maxiter), "xtol": 1e-3, "ftol": 1e-5, "disp": False},
            )
            state = state_from_angles(records, optimized.x, args.family, args.max_states, givens, close_givens)
            samples, state_metrics = sample_state(state, args.shots, 20261030 + ordinal)
            arrays[candidate_id] = samples
            results.append({
                "candidate_id": candidate_id,
                "generator_count": int(generator_count),
                "givens_count": int(args.givens_count),
                "status": "COMPLETED",
                "optimization": {"method": "Powell", "success": bool(optimized.success), "message": str(optimized.message), "iterations": int(getattr(optimized, "nit", -1)), "function_evaluations": int(getattr(optimized, "nfev", -1)), "initial_objective": float(objective(initial)), "final_objective": float(optimized.fun), "target_training_norm": target_norm, "angles": [float(x) for x in optimized.x]},
                "state_metrics": state_metrics,
                "analysis": analyze(samples, h1e, eri, ecore),
                "heldout_validation": heldout_hits(samples, heldout),
                "wall_time_s": float(time.perf_counter() - started),
            })
        except Exception as exc:
            results.append({
                "candidate_id": candidate_id,
                "generator_count": int(generator_count),
                "givens_count": int(args.givens_count),
                "status": "RUNTIME_OR_OPTIMIZATION_LIMIT",
                "error": f"{type(exc).__name__}: {exc}",
                "wall_time_s": float(time.perf_counter() - started),
            })
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_OVERLAP_OPTIMIZED_TRANSITION_SCREEN",
        "system": "2fe_2s_30e_20o",
        "support_source": str(support.relative_to(ROOT)),
        "support_sha256": sha256(support),
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "alternating ranked Dice rows; training optimizes angles and heldout validates transfer"},
        "family": args.family,
        "score_metadata": score_meta,
        "givens_count": int(args.givens_count),
        "givens_one_sided": bool(args.givens_one_sided),
        "selection_policy": "complete Dice training transition graph; Powell angle fitting against training coefficients; public determinants are never appended to samples or recovery",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "max_states": int(args.max_states),
        "maxiter": int(args.maxiter),
        "max_seconds": float(args.max_seconds),
        "angle_bound": float(args.angle_bound),
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(sum(row["wall_time_s"] for row in results)),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": r["candidate_id"], "status": r["status"], "objective": r.get("optimization", {}).get("final_objective"), "unique": r.get("analysis", {}).get("unique_valid_determinants"), "heldout": r.get("heldout_validation"), "K500": r.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for r in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
