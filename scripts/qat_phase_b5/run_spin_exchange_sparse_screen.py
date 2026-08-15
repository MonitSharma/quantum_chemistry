"""Screen a sector-preserving spin-exchange layer.

The operator swaps alpha occupancy on one spatial orbital with beta occupancy
on another and applies the inverse swap as a fermionic double rotation.  It
preserves both N_alpha and N_beta, unlike a generic spin-orbital rotation, and
is distinct from the earlier occupied-to-virtual MP2 double screens because
its holes/particles may be in any spatial orbitals.  Pair selection uses only
canonical exchange-integral magnitudes; no target support or measured output
is used.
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
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, load_fcidump
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB, apply_action

BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/spin_exchange_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_base() -> tuple[list[list[int]], list[float]]:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    row = next(item for item in payload["candidates"] if item["candidate_id"] == "generation_2_hybrid_angle_3")
    return row["graph_edges"], row["parameters"]


def exchange_records(eri: np.ndarray) -> list[dict]:
    records = []
    for p in range(NORB):
        for q in range(p + 1, NORB):
            # The exchange-integral magnitude is a target-free canonical score.
            score = abs(float(eri[p, q, q, p]))
            records.append({"orbitals": [p, q], "exchange_integral": float(eri[p, q, q, p]), "score": score})
    records.sort(key=lambda row: (-row["score"], row["orbitals"]))
    return records


def select_exchange_records(records: list[dict], count: int, policy: str) -> list[dict]:
    if policy == "score_top":
        return records[:count]
    if policy == "occupied_virtual_coverage":
        cross = [row for row in records if row["orbitals"][0] < 15 <= row["orbitals"][1]]
        same = [row for row in records if row not in cross]
        return (cross + same)[:count]
    raise ValueError(f"unknown exchange selection policy: {policy}")


def forward_exchange(alpha: int, beta: int, p: int, q: int):
    # alpha_q beta_p -> alpha_p beta_q
    return apply_action(alpha, beta, [(0, False, q), (1, False, p), (1, True, q), (0, True, p)])


def reverse_exchange(alpha: int, beta: int, p: int, q: int):
    # alpha_p beta_q -> alpha_q beta_p
    return apply_action(alpha, beta, [(0, False, p), (1, False, q), (1, True, p), (0, True, q)])


def apply_exchange(state: dict[tuple[int, int], complex], p: int, q: int, theta: float, max_states: int):
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = forward_exchange(alpha, beta, p, q)
        if forward is not None:
            partner = (forward[0], forward[1])
            pairs[tuple(sorted((determinant, partner)))] = (determinant, partner, forward[2])
        reverse = reverse_exchange(alpha, beta, p, q)
        if reverse is not None:
            source = (reverse[0], reverse[1])
            pairs[tuple(sorted((source, determinant)))] = (source, determinant, reverse[2])
    cosine = float(np.cos(theta))
    sine = float(np.sin(theta))
    updated = dict(state)
    for source, target, sign in pairs.values():
        source_value = state.get(source, 0.0 + 0.0j)
        target_value = state.get(target, 0.0 + 0.0j)
        updated[source] = cosine * source_value - sign * sine * target_value
        updated[target] = sign * sine * source_value + cosine * target_value
    if len(updated) > max_states:
        raise RuntimeError(f"sparse state exceeded max_states={max_states} ({len(updated)})")
    return {key: value for key, value in updated.items() if abs(value) > 1e-14}


def sample_candidate(g_edges, g_angles, records, edge_count: int, angle_scale: float, beta_factor: float, shots: int, seed: int, max_states: int):
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    scaffold_count = min(2 * int(edge_count), len(g_edges))
    for edge, theta in zip(g_edges[:scaffold_count], g_angles[:scaffold_count]):
        factor = beta_factor if int(edge[0]) >= NORB and int(edge[1]) >= NORB else 1.0
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta) * factor, max_states)
    selected = records[:edge_count]
    maximum = max(float(row["score"]) for row in selected) if selected else 1.0
    schedule = []
    for row in selected:
        p, q = row["orbitals"]
        theta = float(angle_scale * row["exchange_integral"] / maximum)
        state = apply_exchange(state, int(p), int(q), theta, max_states)
        schedule.append({"orbitals": [int(p), int(q)], "theta": theta, "exchange_integral": row["exchange_integral"]})
    for edge, theta in reversed(list(zip(g_edges[:scaffold_count], g_angles[:scaffold_count]))):
        factor = beta_factor if int(edge[0]) >= NORB and int(edge[1]) >= NORB else 1.0
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta) * factor, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected_indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected_indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "scaffold_interactions": 2 * scaffold_count, "exchange_count": len(schedule), "exchange_schedule": schedule}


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
    return {"shots": len(rows), "valid_shots": len(valid), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--exchange-counts", nargs="+", type=int, default=[8, 16, 32])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60])
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--selection-policy", choices=("score_top", "occupied_virtual_coverage"), default="score_top")
    parser.add_argument("--beta-factor", type=float, default=1.0)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.max_states <= 0 or args.beta_factor <= 0 or any(value <= 0 for value in args.exchange_counts + args.angle_scales):
        parser.error("shots, counts, scales, and max-states must be positive")
    fcidump = FCIDUMP
    h1e, eri, ecore = load_fcidump(fcidump)
    g_edges, g_angles = load_base()
    records = exchange_records(eri)
    results, arrays = [], {}
    started_all = time.perf_counter()
    ordinal = 0
    for count in args.exchange_counts:
        for scale in args.angle_scales:
            selected_records = select_exchange_records(records, int(count), args.selection_policy)
            candidate_id = f"spin_exchange_{args.selection_policy}_B{args.beta_factor:g}_g{args.givens_pairs}_x{count}_s{scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "exchange_count": int(count), "angle_scale": float(scale), "selection_policy": args.selection_policy, "selected_exchange_records": selected_records, "status": "COMPLETED"}
            try:
                samples, metrics = sample_candidate(g_edges, g_angles, selected_records, int(count), float(scale), float(args.beta_factor), args.shots, 20261040 + ordinal, args.max_states)
                arrays[candidate_id] = samples
                row["state_metrics"] = metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
            ordinal += 1
            print(json.dumps({"candidate_id": candidate_id, "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")}, indent=2))
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_SPIN_EXCHANGE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": f"{args.selection_policy}: canonical-FCIDUMP exchange-integral magnitudes over arbitrary spatial-orbital pairs; no public, DMRG, or measured support",
        "operator_definition": "sector-preserving alpha_q beta_p <-> alpha_p beta_q fermionic double rotations inside U_dagger spin-exchange layer U",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "exchange_counts": [int(value) for value in args.exchange_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "givens_pairs": int(args.givens_pairs),
        "beta_factor": float(args.beta_factor),
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "ranked_exchange_records": records,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "givens_interactions": 4 * int(args.givens_pairs), "exchange_rotations_upper_bound": max(args.exchange_counts), "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "output": str(output.relative_to(ROOT)), "archive": str(archive.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
