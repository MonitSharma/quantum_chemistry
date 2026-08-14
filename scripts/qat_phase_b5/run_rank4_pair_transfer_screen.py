"""Screen a spin-balanced rank-4 double-pair-transfer sampler locally.

The direct operator simultaneously transfers two opposite-spin spatial pairs,
Q(i,j;a,b) = p_a^dagger p_b^dagger p_j p_i - h.c.  It is a genuine
four-electron, number-preserving non-Gaussian operation and is distinct from
the previously screened rank-2 pair-hopping, arbitrary mixed-double, Jastrow,
and direct-triple families.  A factorized pair-rotation control applies the
same motifs as two rank-2 pair transfers, so any benefit from the direct
operator is separately identifiable.

Operator motifs are frozen from the current correlation audit.  Angles use
only canonical-FCIDUMP MP2 pair amplitudes; Dice/Davidson coefficients are not
used as circuit parameters and no target determinant is appended to samples.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_action,
    apply_rotation,
    build_mp2_scores,
)

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/rank4_pair_transfer_screen.json"

MOTIFS_CORE4 = (
    (2, 7, 16, 17),
    (2, 7, 16, 18),
    (3, 7, 16, 17),
    (3, 7, 16, 18),
)
MOTIFS_CORE8 = MOTIFS_CORE4 + (
    (2, 11, 16, 17),
    (2, 11, 16, 18),
    (3, 11, 16, 17),
    (3, 11, 16, 18),
)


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


def pair_amplitudes(h1e: np.ndarray, eri: np.ndarray) -> dict[tuple[int, int], float]:
    records, _, _ = build_mp2_scores(h1e, eri)
    return {
        (int(row["generator"][0]), int(row["generator"][1])): float(row["mp2_amplitude"])
        for row in records
        if int(row["generator"][0]) == int(row["generator"][2]) and int(row["generator"][1]) == int(row["generator"][3])
    }


def motif_amplitude(motif: tuple[int, int, int, int], amplitudes: dict[tuple[int, int], float]) -> float:
    i, j, a, b = motif
    return float(amplitudes.get((i, a), 0.0) * amplitudes.get((j, b), 0.0) - amplitudes.get((i, b), 0.0) * amplitudes.get((j, a), 0.0))


def rank4_forward(alpha: int, beta: int, motif: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b = motif
    # Actions are applied right-to-left: remove both occupied pairs, then add
    # both virtual pairs. The fixed order supplies a deterministic fermionic sign.
    return apply_action(
        alpha,
        beta,
        [
            (0, False, i),
            (1, False, i),
            (0, False, j),
            (1, False, j),
            (1, True, b),
            (0, True, b),
            (1, True, a),
            (0, True, a),
        ],
    )


def rank4_reverse(alpha: int, beta: int, motif: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b = motif
    return apply_action(
        alpha,
        beta,
        [
            (0, False, a),
            (1, False, a),
            (0, False, b),
            (1, False, b),
            (1, True, j),
            (0, True, j),
            (1, True, i),
            (0, True, i),
        ],
    )


def apply_rank4(
    state: dict[tuple[int, int], complex],
    motif: tuple[int, int, int, int],
    theta: float,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = rank4_forward(alpha, beta, motif)
        if forward is not None:
            partner = (forward[0], forward[1])
            pairs[tuple(sorted((determinant, partner)))] = (determinant, partner, forward[2])
        reverse = rank4_reverse(alpha, beta, motif)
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


def all_rank4_motifs() -> list[tuple[int, int, int, int]]:
    return [(i, j, a, b) for i in range(15) for j in range(i + 1, 15) for a in range(15, 20) for b in range(a + 1, 20)]


def hamiltonian_ranked_motifs(amplitudes: dict[tuple[int, int], float], count: int) -> tuple[tuple[int, int, int, int], ...]:
    ranked = sorted(
        all_rank4_motifs(),
        key=lambda motif: (-abs(motif_amplitude(motif, amplitudes)), motif),
    )
    return tuple(ranked[: int(count)])


def sample_candidate(
    g_edges: list[list[int]],
    g_angles: list[float],
    motifs: tuple[tuple[int, int, int, int], ...],
    amplitudes: dict[tuple[int, int], float],
    angle_scale: float,
    givens_pairs: int,
    shots: int,
    seed: int,
    max_states: int,
    mode: str,
) -> tuple[np.ndarray, dict]:
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta), max_states)
    selected = list(motifs)
    magnitudes = [abs(motif_amplitude(motif, amplitudes)) for motif in selected]
    maximum = max(magnitudes, default=1.0)
    angles = [float(angle_scale * motif_amplitude(motif, amplitudes) / maximum) for motif in selected]
    if mode == "random_Q4":
        pool = all_rank4_motifs()
        rng_control = np.random.default_rng(20261012)
        indices = rng_control.choice(len(pool), size=len(selected), replace=False)
        selected = [pool[int(index)] for index in indices]
        angles = [float(angle_scale * magnitude / maximum) for magnitude in magnitudes]
    schedule = []
    for motif, theta in zip(selected, angles):
        if mode == "factorized_pair_rotations":
            i, j, a, b = motif
            pair_rows = [(i, a, i, a), (j, b, j, b)]
            for pair in pair_rows:
                state = apply_rotation(state, pair, float(theta) / 2.0, max_states)
                schedule.append({"operator": "pair_rotation", "generator": list(pair), "theta": float(theta) / 2.0})
        else:
            state = apply_rank4(state, motif, theta, max_states)
            schedule.append({"operator": "direct_rank4", "motif": list(motif), "theta": theta})
    for edge, theta in reversed(list(zip(g_edges[:edge_count], g_angles[:edge_count]))):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    indices = np.random.default_rng(int(seed)).choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "givens_interactions": 2 * edge_count,
        "operator_count": len(selected),
        "mode": mode,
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
    parser.add_argument("--motif-core", choices=("core4", "core8"), default="core4")
    parser.add_argument("--motif-source", choices=("audit_motifs", "hamiltonian_ranked"), default="audit_motifs")
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.max_states <= 0 or any(value <= 0 for value in args.angle_scales):
        parser.error("shots, givens-pairs, angles, and max-states must be positive")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    g_edges, g_angles = load_base()
    amplitudes = pair_amplitudes(h1e, eri)
    motif_count = 4 if args.motif_core == "core4" else 8
    if args.motif_source == "hamiltonian_ranked":
        motifs = hamiltonian_ranked_motifs(amplitudes, motif_count)
    else:
        motifs = MOTIFS_CORE4 if args.motif_core == "core4" else MOTIFS_CORE8
    results, arrays = [], {}
    started_all = time.perf_counter()
    modes = ("direct_rank4", "factorized_pair_rotations", "random_Q4")
    for ordinal, angle_scale in enumerate(args.angle_scales):
        for mode_index, mode in enumerate(modes):
            candidate_id = f"rank4_{args.motif_source}_{args.motif_core}_g{args.givens_pairs}_{mode}_s{angle_scale:g}"
            started = time.perf_counter()
            row = {"candidate_id": candidate_id, "motif_core": args.motif_core, "givens_pairs": int(args.givens_pairs), "angle_scale": float(angle_scale), "mode": mode, "status": "COMPLETED"}
            try:
                samples, metrics = sample_candidate(g_edges, g_angles, motifs, amplitudes, float(angle_scale), args.givens_pairs, args.shots, 20261020 + ordinal * 10 + mode_index, args.max_states, mode)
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
        "status": "LOCAL_ZERO_HQC_RANK4_PAIR_TRANSFER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "selection_policy": ("Hamiltonian-ranked antisymmetrized products of canonical-FCIDUMP MP2 pair amplitudes" if args.motif_source == "hamiltonian_ranked" else "fixed rank-4 motifs from the frozen correlation audit; angles derived only from canonical-FCIDUMP MP2 pair amplitudes"),
        "operator_definition": "direct simultaneous transfer of two opposite-spin spatial electron pairs",
        "modes": list(modes),
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "motif_core": args.motif_core,
        "motif_source": args.motif_source,
        "motifs": [list(motif) for motif in motifs],
        "motif_amplitudes": {":".join(map(str, motif)): motif_amplitude(motif, amplitudes) for motif in motifs},
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector rank-4 determinant rotations",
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
