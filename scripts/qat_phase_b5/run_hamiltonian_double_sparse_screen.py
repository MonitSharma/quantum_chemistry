"""Screen Hamiltonian-driven mixed-spin double excitations with a sparse state map.

This is a zero-HQC local diagnostic.  Unlike the earlier public-support-derived
double screen, generator selection and signed angles come only from the
canonical natural-basis Hamiltonian and its deterministic MP2 denominator.
The sparse simulator applies each number-preserving double-excitation rotation
directly in the fixed (15, 15) particle sector, avoiding a 40-qubit Pauli
decomposition while preserving the determinant amplitudes used for sampling.
No public determinant is appended to the measured proposal or recovery space.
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

NORB = 20
NOCC = 15
NVE = NORB - NOCC
NELEC = (15, 15)
HF = (1 << NOCC) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_double_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_fcidump(path: Path):
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    parsed = fcidump.read(str(path))
    h1e = np.asarray(parsed.get("H1", parsed.get("h1e")), dtype=float)
    eri_raw = np.asarray(parsed.get("H2", parsed.get("h2e")), dtype=float)
    eri = np.asarray(ao2mo.restore(1, eri_raw, NORB), dtype=float)
    return h1e, eri, float(parsed.get("ecore", parsed.get("ECORE", 0.0)))


def build_mp2_scores(h1e: np.ndarray, eri: np.ndarray) -> tuple[list[dict], np.ndarray, np.ndarray]:
    """Return Hamiltonian-ranked alpha/beta doubles and their signed amplitudes."""
    fock = np.asarray(h1e, dtype=float).copy()
    for p in range(NORB):
        for q in range(NORB):
            fock[p, q] += sum(2.0 * eri[p, q, i, i] - eri[p, i, i, q] for i in range(NOCC))
    eps = np.diag(fock).copy()
    records = []
    for i in range(NOCC):
        for a in range(NOCC, NORB):
            for j in range(NOCC):
                for b in range(NOCC, NORB):
                    denominator = float(eps[i] + eps[j] - eps[a] - eps[b])
                    if abs(denominator) < 1e-10:
                        continue
                    coupling = float(2.0 * eri[i, a, j, b] - eri[i, b, j, a])
                    amplitude = coupling / denominator
                    records.append({
                        "generator": [i, a, j, b],
                        "coupling": coupling,
                        "denominator": denominator,
                        "mp2_amplitude": amplitude,
                        "score": abs(amplitude),
                    })
    records.sort(key=lambda row: (-row["score"], row["generator"]))
    return records, eps, fock


def parity(mask: int, mode: int) -> int:
    return -1 if ((mask & ((1 << mode) - 1)).bit_count() & 1) else 1


def apply_action(alpha: int, beta: int, actions: list[tuple[int, bool, int]]) -> tuple[int, int, int] | None:
    """Apply right-to-left fermionic actions, returning the partner and sign."""
    mask = int(alpha) | (int(beta) << NORB)
    sign = 1
    for mode, create, orbital in actions:
        global_mode = orbital + (NORB if mode else 0)
        occupied = bool(mask & (1 << global_mode))
        if create == occupied:
            return None
        sign *= parity(mask, global_mode)
        if create:
            mask |= 1 << global_mode
        else:
            mask &= ~(1 << global_mode)
    return mask & ((1 << NORB) - 1), (mask >> NORB) & ((1 << NORB) - 1), sign


def forward_pair(alpha: int, beta: int, generator: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, a, j, b = generator
    # T = a^†_{a,alpha} a^†_{b,beta} a_{j,beta} a_{i,alpha}.
    return apply_action(alpha, beta, [(0, False, i), (1, False, j), (1, True, b), (0, True, a)])


def reverse_pair(alpha: int, beta: int, generator: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    i, a, j, b = generator
    # T^dagger = a^†_{i,alpha} a^†_{j,beta} a_{b,beta} a_{a,alpha}.
    return apply_action(alpha, beta, [(0, False, a), (1, False, b), (1, True, j), (0, True, i)])


def apply_rotation(state: dict[tuple[int, int], complex], generator: tuple[int, int, int, int], theta: float, max_states: int) -> dict[tuple[int, int], complex]:
    pairs: dict[tuple[tuple[int, int], tuple[int, int]], tuple[tuple[int, int], tuple[int, int], int]] = {}
    for determinant in list(state):
        alpha, beta = determinant
        forward = forward_pair(alpha, beta, generator)
        if forward is not None:
            partner = (forward[0], forward[1])
            key = tuple(sorted((determinant, partner)))
            pairs[key] = (determinant, partner, forward[2])
        reverse = reverse_pair(alpha, beta, generator)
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


def sparse_sample(generators: list[tuple[int, int, int, int]], angles: list[float], shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    samples = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in samples], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    ordering, ranking = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in determinants]), nelec=NELEC)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    return {
        "shots": int(len(rows)),
        "valid_shots": int(len(valid)),
        "unique_valid_determinants": int(len(ordering)),
        "mixed_spin_valid_shots": int(sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid)),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[8, 16, 32])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    h1e, eri, ecore = load_fcidump(fcidump)
    records, orbital_energies, _ = build_mp2_scores(h1e, eri)
    max_score = max(row["score"] for row in records)
    rows_by_candidate = {}
    results = []
    started_all = time.perf_counter()
    for generator_count in args.generator_counts:
        selected = records[: int(generator_count)]
        generators = [tuple(row["generator"]) for row in selected]
        normalized = [float(row["mp2_amplitude"] / max_score) for row in selected]
        for angle_scale in args.angle_scales:
            candidate_id = f"hamiltonian_double_sparse_J{generator_count}_S{angle_scale:g}"
            started = time.perf_counter()
            angles = [float(angle_scale * value) for value in normalized]
            rows, state_metrics = sparse_sample(generators, angles, args.shots, 20260819 + len(results), args.max_states)
            rows_by_candidate[candidate_id] = rows
            results.append({
                "candidate_id": candidate_id,
                "generator_count": int(generator_count),
                "angle_scale": float(angle_scale),
                "generators": [list(generator) for generator in generators],
                "normalized_angles": angles,
                "state_metrics": state_metrics,
                "analysis": analyze(rows, h1e, eri, ecore),
                "wall_time_s": time.perf_counter() - started,
            })
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_HAMILTONIAN_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "basis": "public natural-orbital FCIDUMP; Hamiltonian only for generator ranking",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "selection_policy": "top mixed-spin MP2-amplitude-ranked Hamiltonian couplings; no public support rows used",
        "recovery_policy": "frequency-ranked measured support only; no Hamiltonian-ranked padding",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector determinant rotation",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "orbital_energies": [float(value) for value in orbital_energies],
        "ranked_generators": records[: max(args.generator_counts)],
        "raw_sample_archive": str(archive.relative_to(ROOT)),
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
