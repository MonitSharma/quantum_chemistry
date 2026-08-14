"""Screen a Hamiltonian-only mixed-rank triple-excitation sparse sampler.

This is a zero-HQC diagnostic.  Each generator is a number-preserving
alpha-alpha double plus beta single excitation.  Generator scores are built
only from canonical-FCIDUMP Fock/integral couplings and perturbative
denominators; no public support, DMRG determinant, or measured determinant is
used to choose or pad the proposal state.  Recovery is frequency-ranked
measured support only.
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
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import apply_action, load_fcidump

NORB = 20
NOCC = 15
NELEC = (15, 15)
HF = (1 << NOCC) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_triple_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parity(mask: int, mode: int) -> int:
    return -1 if ((mask & ((1 << mode) - 1)).bit_count() & 1) else 1


def forward_triple(alpha: int, beta: int, generator: tuple[int, int, int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b, k, c = generator
    # T = a†_{aα} a†_{bα} a†_{cβ} a_{kβ} a_{jα} a_{iα}.
    return apply_action(alpha, beta, [(0, False, i), (0, False, j), (1, False, k), (1, True, c), (0, True, b), (0, True, a)])


def reverse_triple(alpha: int, beta: int, generator: tuple[int, int, int, int, int, int]) -> tuple[int, int, int] | None:
    i, j, a, b, k, c = generator
    # T† = a†_{iα} a†_{jα} a†_{kβ} a_{cβ} a_{bα} a_{aα}.
    return apply_action(alpha, beta, [(0, False, a), (0, False, b), (1, False, c), (1, True, k), (0, True, j), (0, True, i)])


def apply_rotation(
    state: dict[tuple[int, int], complex],
    generator: tuple[int, int, int, int, int, int],
    theta: float,
    max_states: int,
) -> dict[tuple[int, int], complex]:
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = forward_triple(alpha, beta, generator)
        if forward is not None:
            partner = (forward[0], forward[1])
            key = tuple(sorted((determinant, partner)))
            pairs[key] = (determinant, partner, forward[2])
        reverse = reverse_triple(alpha, beta, generator)
        if reverse is not None:
            source = (reverse[0], reverse[1])
            key = tuple(sorted((source, determinant)))
            pairs[key] = (source, determinant, reverse[2])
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


def build_triple_scores(h1e: np.ndarray, eri: np.ndarray) -> list[dict]:
    """Rank triples by a signed product of Hamiltonian-only singles/doubles."""
    fock = np.asarray(h1e, dtype=float).copy()
    for p in range(NORB):
        for q in range(NORB):
            fock[p, q] += sum(2.0 * eri[p, q, i, i] - eri[p, i, i, q] for i in range(NOCC))
    eps = np.diag(fock).copy()
    records: list[dict] = []
    for i in range(NOCC):
        for j in range(i + 1, NOCC):
            for a in range(NOCC, NORB):
                for b in range(a + 1, NORB):
                    alpha_coupling = float(eri[i, a, j, b] - eri[i, b, j, a])
                    alpha_denom = float(eps[i] + eps[j] - eps[a] - eps[b])
                    if abs(alpha_denom) < 1e-10:
                        continue
                    alpha_amp = alpha_coupling / alpha_denom
                    for k in range(NOCC):
                        for c in range(NOCC, NORB):
                            beta_denom = float(eps[k] - eps[c])
                            if abs(beta_denom) < 1e-10:
                                continue
                            beta_amp = float(fock[k, c]) / beta_denom
                            signed = float(alpha_amp * beta_amp)
                            if abs(signed) <= 1e-14:
                                continue
                            records.append({
                                "generator": [i, j, a, b, k, c],
                                "alpha_double_amplitude": float(alpha_amp),
                                "beta_single_amplitude": float(beta_amp),
                                "signed_score": signed,
                                "score": abs(signed),
                            })
    records.sort(key=lambda row: (-row["score"], row["generator"]))
    return records


def sample(generators: list[tuple[int, int, int, int, int, int]], angles: list[float], shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability norm")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    selected = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in selected], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    ordered, ranking = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid]), nelec=NELEC)
    fixed: dict[str, dict] = {}
    for k in (100, 500):
        if len(ordered) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordered[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "unique_valid_determinants": int(len(ordered)),
        "mixed_spin_valid_shots": int(sum(det.alpha != hf.alpha and det.beta != hf.beta for det in valid)),
        "fixed_budget_variational": fixed,
        "ranking": ranking,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=2000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[4, 8, 16])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.20, 0.40, 0.60])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    records = build_triple_scores(h1e, eri)
    if not records:
        raise RuntimeError("Hamiltonian produced no nonzero triple scores")
    max_score = float(records[0]["score"])
    rows_by_candidate: dict[str, np.ndarray] = {}
    results: list[dict] = []
    started_all = time.perf_counter()
    for count in args.generator_counts:
        chosen = records[: int(count)]
        generators = [tuple(row["generator"]) for row in chosen]
        normalized = [float(row["signed_score"] / max_score) for row in chosen]
        for scale in args.angle_scales:
            candidate_id = f"hamiltonian_triple_sparse_J{count}_S{scale:g}"
            started = time.perf_counter()
            rows, metrics = sample(generators, [float(scale * value) for value in normalized], args.shots, 20260824 + len(results), args.max_states)
            rows_by_candidate[candidate_id] = rows
            results.append({
                "candidate_id": candidate_id,
                "generator_count": int(count),
                "angle_scale": float(scale),
                "generators": [list(generator) for generator in generators],
                "normalized_angles": [float(scale * value) for value in normalized],
                "state_metrics": metrics,
                "analysis": analyze(rows, h1e, eri, ecore),
                "wall_time_s": time.perf_counter() - started,
            })
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_HAMILTONIAN_TRIPLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "selection_policy": "canonical-FCIDUMP signed product of alpha-alpha MP2-like doubles and beta singles; no public or DMRG support used",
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
        "ranked_generators": records[: max(args.generator_counts)],
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "states": row["state_metrics"]["state_count"], "unique": row["analysis"]["unique_valid_determinants"], "mixed": row["analysis"]["mixed_spin_valid_shots"], "K100": row["analysis"]["fixed_budget_variational"].get("100"), "K500": row["analysis"]["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
