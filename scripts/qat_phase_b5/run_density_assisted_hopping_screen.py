"""Screen a zero-HQC density-assisted hopping sampler.

The correlated layer contains conditional same-spin hopping operators

    exp[-i theta n_{k,bar(sigma)} (a^dagger_{a,sigma} a_{i,sigma} - h.c.)].

These are number preserving but non-Gaussian: the hopping amplitude depends on
the occupation of an opposite-spin orbital.  This is deliberately distinct
from the diagonal density-density Jastrow family and from unconditional
fermionic double rotations.  Operator selection uses only the canonical
FCIDUMP; no public target determinants are appended to samples or recovery.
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import (
    apply_givens,
    load_fcidump,
    one_body_pair,
)
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    build_mp2_scores,
)

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/density_assisted_hopping_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_base() -> tuple[list[list[int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return row["graph_edges"], row["parameters"]


def build_records(h1e: np.ndarray, eri: np.ndarray) -> dict[int, list[dict]]:
    """Rank FCIDUMP density-assisted hops separately for both directions."""
    _, eps, _ = build_mp2_scores(h1e, eri)
    result: dict[int, list[dict]] = {0: [], 1: []}
    for spin in (0, 1):
        control_spin = 1 - spin
        for control in range(15):
            for left in range(15):
                for right in range(15, NORB):
                    coupling = float(eri[left, right, control, control])
                    denominator = float(eps[left] - eps[right])
                    if abs(coupling) <= 1e-14 or abs(denominator) <= 1e-10:
                        continue
                    amplitude = coupling / denominator
                    result[spin].append(
                        {
                            "spin": spin,
                            "control_spin": control_spin,
                            "control": control,
                            "left": left,
                            "right": right,
                            "coupling": coupling,
                            "denominator": denominator,
                            "amplitude": amplitude,
                            "score": abs(amplitude),
                        }
                    )
        result[spin].sort(key=lambda row: (-row["score"], row["control"], row["left"], row["right"]))
    return result


def select_balanced(records: list[dict], count: int) -> list[dict]:
    """Select strong hops while covering controls and target orbital pairs."""
    if count <= 0:
        return []
    selected: list[dict] = []
    used_controls: set[int] = set()
    used_hops: set[tuple[int, int]] = set()
    for row in records:
        hop = (int(row["left"]), int(row["right"]))
        if int(row["control"]) not in used_controls and hop not in used_hops:
            selected.append(row)
            used_controls.add(int(row["control"]))
            used_hops.add(hop)
            if len(selected) >= count:
                return selected
    for row in records:
        if row not in selected:
            selected.append(row)
            if len(selected) >= count:
                break
    return selected


def apply_controlled_hop(
    state: dict[tuple[int, int], complex],
    row: dict,
    theta: float,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    """Apply one exact conditional Givens rotation in the joint determinant basis."""
    spin = int(row["spin"])
    control = int(row["control"])
    left = int(row["left"]) + spin * NORB
    right = int(row["right"]) + spin * NORB
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        control_mask = beta if spin == 0 else alpha
        if not (int(control_mask) & (1 << control)):
            continue
        forward = one_body_pair(alpha, beta, left, right)
        if forward is not None:
            partner = (forward[0], forward[1])
            pairs[tuple(sorted((determinant, partner)))] = (determinant, partner, forward[2])
        reverse = one_body_pair(alpha, beta, right, left)
        if reverse is not None:
            source = (reverse[0], reverse[1])
            pairs[tuple(sorted((source, determinant)))] = (source, determinant, reverse[2])
    cosine = float(np.cos(theta))
    sine = float(np.sin(theta))
    updated = dict(state)
    for source, target, sign in pairs.values():
        source_value = state.get(source, 0.0j)
        target_value = state.get(target, 0.0j)
        updated[source] = cosine * source_value - sign * sine * target_value
        updated[target] = sign * sine * source_value + cosine * target_value
    if len(updated) > max_states:
        raise RuntimeError(f"sparse state exceeded max_states={max_states} ({len(updated)})")
    return {key: value for key, value in updated.items() if abs(value) > 1e-14}


def sample_candidate(
    g_edges: list[list[int]],
    g_angles: list[float],
    records: dict[int, list[dict]],
    operator_count: int,
    angle_scale: float,
    givens_pairs: int,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta), max_states)
    chosen = {spin: select_balanced(records[spin], operator_count) for spin in (0, 1)}
    magnitudes = [abs(float(row["amplitude"])) for spin in (0, 1) for row in chosen[spin]]
    maximum = max(magnitudes, default=1.0)
    schedule = []
    for index in range(max(len(chosen[0]), len(chosen[1]))):
        for spin in (0, 1):
            if index >= len(chosen[spin]):
                continue
            row = chosen[spin][index]
            theta = float(angle_scale * row["amplitude"] / maximum)
            state = apply_controlled_hop(state, row, theta, max_states)
            schedule.append({"spin": spin, "control": row["control"], "left": row["left"], "right": row["right"], "theta": theta})
    for edge, theta in reversed(list(zip(g_edges[:edge_count], g_angles[:edge_count]))):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "givens_interactions": 2 * edge_count,
        "controlled_hop_count": len(schedule),
        "schedule": schedule,
    }


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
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
    return {
        "valid_shots": len(valid),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--operator-count", type=int, default=8, help="controlled hops per spin direction")
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.operator_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.angle_scales):
        parser.error("shots, counts, angles, and max-states must be positive")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    records = build_records(h1e, eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    for index, angle_scale in enumerate(args.angle_scales):
        candidate_id = f"density_assisted_g{args.givens_pairs}_c{args.operator_count}_s{angle_scale:g}"
        started = time.perf_counter()
        row = {"candidate_id": candidate_id, "givens_pairs": int(args.givens_pairs), "operator_count_per_spin": int(args.operator_count), "angle_scale": float(angle_scale), "status": "COMPLETED"}
        try:
            samples, metrics = sample_candidate(g_edges, g_angles, records, args.operator_count, float(angle_scale), args.givens_pairs, args.shots, 20261001 + index, args.max_states)
            arrays[candidate_id] = samples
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
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DENSITY_ASSISTED_HOPPING_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "canonical-FCIDUMP density-assisted hopping amplitudes ranked by opposite-spin-conditioned two-electron coupling; no target support used",
        "operator_definition": "n_control_opposite_spin times same-spin one-body anti-Hermitian hop",
        "ordering": "U_dagger_controlled_hops_U",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "operator_count_per_spin": int(args.operator_count),
        "angle_scales": [float(value) for value in args.angle_scales],
        "ranked_records_alpha_controlled_beta": records[0][: max(1, args.operator_count)],
        "ranked_records_beta_controlled_alpha": records[1][: max(1, args.operator_count)],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector conditional hopping rotations",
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "mixed": row.get("analysis", {}).get("mixed_spin_valid_shots"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
