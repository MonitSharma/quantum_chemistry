"""Screen DMRG-CSF-derived mixed-spin doubles with an exact sparse simulator.

The partial SU(2) DMRG export is used only to rank spatial hole/particle
transition motifs.  Its CSF configurations are not interpreted as alpha/beta
determinants and are never inserted into the measured proposal or recovery
space.  The resulting mixed-spin generators are applied directly in the
fixed (15,15) sector, avoiding a large Jordan--Wigner Pauli expansion.
"""
from __future__ import annotations

import argparse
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import apply_rotation
from scripts.qat_phase_b5.run_natural_target_graph_screen import load_fcidump

NORB = 20
NOCC = 15
NELEC = (15, 15)
HF = (1 << NOCC) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/dmrg/mps_csf_samples.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_double_sparse_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def select_generators(samples_path: Path, extraction_path: Path, count: int, max_samples: int) -> tuple[list[dict], dict]:
    extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    ordering = np.asarray(extraction["ordering_indices"], dtype=int)
    if ordering.shape != (NORB,) or not np.array_equal(np.sort(ordering), np.arange(NORB)):
        raise ValueError("DMRG ordering_indices is not a permutation")
    archive = np.load(samples_path, allow_pickle=False)
    configurations = np.asarray(archive["configurations"], dtype=np.int8)
    coefficients = np.asarray(archive["coefficients"], dtype=float)
    original_sample_count = int(len(configurations))
    if max_samples < len(configurations):
        keep = np.argsort(-(coefficients * coefficients), kind="stable")[:max_samples]
        configurations = configurations[keep]
        coefficients = coefficients[keep]
    hf_site = np.asarray([2 if int(ordering[site]) < NOCC else 0 for site in range(NORB)], dtype=np.int8)
    holes = np.maximum(hf_site[None, :] - configurations, 0).astype(float)
    particles = np.maximum(configurations - hf_site[None, :], 0).astype(float)
    weights = coefficients * coefficients
    # Weighted mixed-spin generator score: each factor counts the number of
    # hole/particle units in a CSF relative to the mapped RHF occupation.
    records = defaultdict(float)
    for site_i in range(NORB):
        for site_a in range(NORB):
            if int(ordering[site_i]) >= NOCC or int(ordering[site_a]) < NOCC:
                continue
            for site_j in range(NORB):
                for site_b in range(NORB):
                    if int(ordering[site_j]) >= NOCC or int(ordering[site_b]) < NOCC:
                        continue
                    score = float(np.sum(weights * holes[:, site_i] * particles[:, site_a] * holes[:, site_j] * particles[:, site_b]))
                    if score > 0.0:
                        generator = (int(ordering[site_i]), int(ordering[site_a]), int(ordering[site_j]), int(ordering[site_b]))
                        records[generator] += score
    ranked = sorted(records.items(), key=lambda item: (-item[1], item[0]))
    selected = [{"generator": list(generator), "weighted_transition_score": float(score)} for generator, score in ranked[:count]]
    return selected, {
        "sample_count": int(len(configurations)),
        "original_sample_count": original_sample_count,
        "sample_selection": "largest coefficient-squared DMRG CSF samples" if max_samples < original_sample_count else "all extracted DMRG CSF samples",
        "configuration_shape": list(configurations.shape),
        "raw_coefficient_mass": float(np.sum(weights)),
        "ordering_indices_site_to_canonical": ordering.tolist(),
        "hf_occupied_canonical": list(range(NOCC)),
        "selection_definition": "coefficient-squared weighted product of alpha-hole, alpha-particle, beta-hole, beta-particle units in mapped SU(2) CSFs",
    }


def sample(generators: list[tuple[int, int, int, int]], angles: list[float], shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state = {(HF, HF): 1.0 + 0.0j}
    for generator, angle in zip(generators, angles):
        state = apply_rotation(state, generator, float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("invalid sparse-state probability norm")
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    ordering, ranking = rank_quantum_samples(np.asarray([det.to_bool_array(NORB) for det in valid]), nelec=NELEC)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"shots": len(rows), "valid_shots": len(valid), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "fixed_budget_variational": fixed, "ranking": ranking}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--extraction", type=Path, default=DEFAULT_EXTRACTION)
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[8, 16, 32])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.20, 0.40, 0.60])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--max-samples", type=int, default=100_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.max_samples <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, max-samples, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    extraction = args.extraction if args.extraction.is_absolute() else ROOT / args.extraction
    samples_path = args.samples if args.samples.is_absolute() else ROOT / args.samples
    h1e, eri, ecore = load_fcidump(fcidump)
    selected, selection_metadata = select_generators(samples_path, extraction, max(args.generator_counts), args.max_samples)
    top_score = max(row["weighted_transition_score"] for row in selected) or 1.0
    rows_by_candidate, results = {}, []
    started_all = time.perf_counter()
    for count in args.generator_counts:
        generators = [tuple(row["generator"]) for row in selected[:count]]
        normalized = [float(row["weighted_transition_score"] / top_score) for row in selected[:count]]
        for scale in args.angle_scales:
            candidate_id = f"dmrg_double_sparse_J{count}_S{scale:g}"
            started = time.perf_counter()
            rows, state_metrics = sample(generators, [float(scale * value) for value in normalized], args.shots, 20260823 + len(results), args.max_states)
            rows_by_candidate[candidate_id] = rows
            results.append({"candidate_id": candidate_id, "generator_count": int(count), "angle_scale": float(scale), "generators": [list(generator) for generator in generators], "normalized_angles": [float(scale * value) for value in normalized], "state_metrics": state_metrics, "analysis": analyze(rows, h1e, eri, ecore), "wall_time_s": time.perf_counter() - started})
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DMRG_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "dmrg_extraction_source": str(extraction.relative_to(ROOT)),
        "dmrg_extraction_sha256": sha256(extraction),
        "dmrg_samples_source": str(samples_path.relative_to(ROOT)),
        "dmrg_samples_sha256": sha256(samples_path),
        "selection_metadata": selection_metadata,
        "selection_policy": "partial-DMRG CSF transition motifs only; no DMRG determinant is a quantum proposal or recovery determinant",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_samples": int(args.max_samples),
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "states": row["state_metrics"]["state_count"], "unique": row["analysis"]["unique_valid_determinants"], "mixed": row["analysis"]["mixed_spin_valid_shots"], "K100": row["analysis"]["fixed_budget_variational"].get("100"), "K500": row["analysis"]["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
