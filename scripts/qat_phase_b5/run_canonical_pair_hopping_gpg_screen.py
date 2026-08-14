"""Screen a canonical spin-adapted pair-hopping G-P-G sampler.

The pair layer is restricted to opposite-spin spatial pair transfers
``i_alpha,i_beta -> a_alpha,a_beta``.  It is therefore a distinct
non-Gaussian secondary family rather than another arbitrary mixed-spin-double
screen.  The sparse determinant rotation is exactly the same number-preserving
fermionic action used by the existing local diagnostics; no dense gate is
inserted and no provider is called.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB, apply_rotation, build_mp2_scores

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_pair_hopping_gpg_screen.json"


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


def pair_records(records: list[dict], count: int) -> list[dict]:
    pairs = [row for row in records if row["generator"][0] == row["generator"][2] and row["generator"][1] == row["generator"][3]]
    pairs.sort(key=lambda row: (-row["score"], row["generator"]))
    return pairs[: int(count)]


def all_pair_generators() -> list[tuple[int, int, int, int]]:
    return [(i, a, i, a) for i in range(15) for a in range(15, 20)]


def sample_candidate(g_edges, g_angles, pairs, pair_scale, givens_pairs, shots, seed, max_states, random_control=False):
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    # U^dagger: reverse sign of the frozen generation-2 Givens scaffold.
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta), max_states)
    chosen = list(pairs)
    magnitudes = [abs(float(row["mp2_amplitude"])) for row in chosen]
    max_magnitude = max(magnitudes, default=1.0)
    if random_control and chosen:
        rng_control = np.random.default_rng(20260910)
        pool = all_pair_generators()
        selected = rng_control.choice(len(pool), size=len(chosen), replace=False)
        signs = rng_control.choice(np.asarray([-1.0, 1.0]), size=len(chosen))
        generators = [pool[int(index)] for index in selected]
        angles = [float(sign * magnitude / max_magnitude * pair_scale) for sign, magnitude in zip(signs, magnitudes)]
    else:
        generators = [tuple(int(value) for value in row["generator"]) for row in chosen]
        angles = [float(pair_scale * row["mp2_amplitude"] / max_magnitude) for row in chosen]
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, angle, max_states)
    # U: return through the same frozen scaffold in the inverse order.
    for edge, theta in reversed(list(zip(g_edges[:edge_count], g_angles[:edge_count]))):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    selected = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max()), "givens_interactions": 2 * edge_count, "pair_rotations": len(generators), "pair_generators": [list(g) for g in generators], "pair_angles": angles}


def analyze(rows, h1e, eri, ecore):
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    if not valid:
        return {"valid_shots": 0, "unique_valid_determinants": 0, "fixed_budget_variational": {}}
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"valid_shots": len(valid), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--pair-count", type=int, default=8)
    parser.add_argument("--pair-scale", type=float, default=0.30)
    parser.add_argument("--include-baseline", action="store_true")
    parser.add_argument("--include-random-control", action="store_true")
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.pair_count < 0 or args.pair_scale <= 0 or args.max_states <= 0:
        parser.error("shots, counts, scale, and max-states are invalid")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    records, _, _ = build_mp2_scores(h1e, eri)
    selected_pairs = pair_records(records, args.pair_count)
    results, arrays = [], {}
    arms = []
    if args.include_baseline:
        arms.append(("baseline", [], False))
    if args.pair_count > 0:
        arms.append(("pair_hopping", selected_pairs, False))
        if args.include_random_control:
            arms.append(("random_pair_control", selected_pairs, True))
    started_all = time.perf_counter()
    for ordinal, (label, pairs, random_control) in enumerate(arms):
        candidate_id = f"canonical_pair_hopping_g{args.givens_pairs}_p{args.pair_count}_{label}"
        started = time.perf_counter()
        row = {"candidate_id": candidate_id, "label": label, "givens_pairs": int(args.givens_pairs), "pair_count": int(args.pair_count), "pair_scale": float(args.pair_scale), "status": "COMPLETED"}
        try:
            samples, metrics = sample_candidate(g_edges, g_angles, pairs, args.pair_scale, args.givens_pairs, args.shots, 20260911 + ordinal, args.max_states, random_control=random_control)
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
        "status": "LOCAL_ZERO_HQC_CANONICAL_PAIR_HOPPING_GPG_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": "opposite-spin same-spatial-orbital pair transfers ranked by canonical FCIDUMP MP2 amplitude; matched random pair control uses identical angle magnitudes",
        "ordering": "U_dagger_pair_layer_U",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "pair_count": int(args.pair_count),
        "pair_scale": float(args.pair_scale),
        "pair_records": selected_pairs,
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "givens_interactions": 4 * int(args.givens_pairs), "pair_rotations": int(args.pair_count), "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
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
