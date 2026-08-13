"""Screen a DMRG-transition-derived G-J-G sampler locally.

The partial block2 SU(2) MPS export is not treated as a determinant reference
or a converged energy.  Its coefficient-weighted spatial CSF occupations are
used only to rank occupied-to-virtual transition edges.  The recorded DMRG
site permutation maps those edges back to the canonical FCIDUMP basis.  No
DMRG configuration is inserted into samples or recovery.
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

from chemistry.budget_sqd.correlated_sampler import CorrelatedSamplerSpec, resource_metrics
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, apply_jastrow
from scripts.qat_phase_b5.run_natural_target_graph_screen import load_fcidump

NORB = 20
NELEC = (15, 15)
NOCC = 15
HF = (1 << NOCC) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/dmrg/mps_csf_samples.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_transition_sampler_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def transition_graph(samples_path: Path, extraction_path: Path, max_edges: int) -> tuple[list[tuple[int, int, float]], dict]:
    extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    ordering = np.asarray(extraction["ordering_indices"], dtype=int)
    if ordering.shape != (NORB,) or not np.array_equal(np.sort(ordering), np.arange(NORB)):
        raise ValueError("DMRG ordering_indices is not a permutation of 20 orbitals")
    archive = np.load(samples_path, allow_pickle=False)
    configurations = np.asarray(archive["configurations"], dtype=np.int8)
    coefficients = np.asarray(archive["coefficients"], dtype=float)
    if configurations.shape[1] != NORB or len(configurations) != len(coefficients):
        raise ValueError("DMRG configuration/coefficient shapes are inconsistent")
    # ordering[site] is the original FCIDUMP orbital at that DMRG site.
    hf_site = np.asarray([2 if int(ordering[site]) < NOCC else 0 for site in range(NORB)], dtype=np.int8)
    holes = np.maximum(hf_site[None, :] - configurations, 0).astype(float)
    particles = np.maximum(configurations - hf_site[None, :], 0).astype(float)
    weights = coefficients * coefficients
    score_site = holes.T @ (weights[:, None] * particles)
    records = []
    for site_hole in range(NORB):
        for site_particle in range(NORB):
            original_hole = int(ordering[site_hole])
            original_particle = int(ordering[site_particle])
            if original_hole < NOCC and original_particle >= NOCC:
                records.append({"edge": [original_hole, original_particle], "site_edge": [site_hole, site_particle], "weighted_transition_score": float(score_site[site_hole, site_particle])})
    records.sort(key=lambda row: (-row["weighted_transition_score"], row["edge"]))
    selected = records[:max_edges]
    return [(int(row["edge"][0]), int(row["edge"][1]), float(row["weighted_transition_score"])) for row in selected], {
        "sample_count": int(len(configurations)),
        "configuration_shape": list(configurations.shape),
        "raw_coefficient_mass": float(np.sum(weights)),
        "ordering_indices_site_to_canonical": ordering.tolist(),
        "hf_occupied_canonical": list(range(NOCC)),
        "selected_transition_edges": selected,
        "selection_definition": "coefficient-squared weighted hole-unit times particle-unit occupancy transitions from partial SU(2) CSF samples",
    }


def make_spec(edges: list[tuple[int, int, float]], jcount: int, gscale: float, jscale: float, ordering: str) -> CorrelatedSamplerSpec:
    selected = edges[:max(19, jcount)]
    top = max(value for _, _, value in selected) or 1.0
    g_edges = tuple([(left, right) for left, right, _ in selected[:19]] + [(NORB + left, NORB + right) for left, right, _ in selected[:19]])
    spatial_angles = [float(gscale * (0.35 + 0.65 * score / top)) for _, _, score in selected[:19]]
    g_angles = tuple(spatial_angles + spatial_angles)
    j_selected = edges[:jcount]
    j_edges = tuple((left, NORB + right) for left, right, _ in j_selected)
    j_angles = tuple(float(jscale * (0.35 + 0.65 * score / top)) for _, _, score in j_selected)
    return CorrelatedSamplerSpec(
        candidate_id=f"dmrg_transition_g_j_g_J{jcount}_G{gscale:g}_S{jscale:g}{'_LUCJ' if ordering != 'g_j_g' else ''}",
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=j_edges,
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260822,
        ordering=ordering,
        source_artifacts=(str(DEFAULT_SAMPLES.relative_to(ROOT)), str(DEFAULT_EXTRACTION.relative_to(ROOT))),
        rationale="partial-DMRG coefficient-weighted occupied-to-virtual transition graph; DMRG configurations are not proposal determinants",
    )


def sparse_sample(spec: CorrelatedSamplerSpec, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    first_angles = tuple(-float(x) for x in spec.g1_angles) if spec.ordering == "lucj_u_j_u_dagger" else spec.g1_angles
    for edge, angle in zip(spec.g1_edges, first_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    state = apply_jastrow(state, [list(edge) for edge in spec.jastrow_edges], list(spec.jastrow_angles))
    for edge, angle in zip(spec.g2_edges, spec.g2_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("invalid sparse state norm")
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
    return {"shots": int(len(rows)), "valid_shots": len(valid), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "fixed_budget_variational": fixed, "ranking": ranking}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--extraction", type=Path, default=DEFAULT_EXTRACTION)
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--jcounts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--gscales", nargs="+", type=float, default=[0.18, 0.30, 0.42])
    parser.add_argument("--jscale", type=float, default=0.18)
    parser.add_argument("--ordering", choices=("g_j_g", "lucj_u_j_u_dagger"), default="g_j_g")
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.jcounts + args.gscales) or args.jscale <= 0:
        parser.error("shots, jcounts, gscales, jscale, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    extraction = args.extraction if args.extraction.is_absolute() else ROOT / args.extraction
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    h1e, eri, ecore = load_fcidump(fcidump)
    edges, graph_metadata = transition_graph(samples, extraction, max(max(args.jcounts), 19))
    rows_by_candidate, results = {}, []
    started_all = time.perf_counter()
    for jcount in args.jcounts:
        for gscale in args.gscales:
            spec = make_spec(edges, int(jcount), float(gscale), float(args.jscale), args.ordering)
            started = time.perf_counter()
            rows, state_metrics = sparse_sample(spec, args.shots, 20260822 + len(results), args.max_states)
            rows_by_candidate[spec.candidate_id] = rows
            results.append({"candidate": spec.manifest(), "resource_metrics": resource_metrics(spec), "state_metrics": state_metrics, "analysis": analyze(rows, h1e, eri, ecore), "wall_time_s": time.perf_counter() - started})
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DMRG_TRANSITION_SAMPLER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "dmrg_extraction_source": str(extraction.relative_to(ROOT)),
        "dmrg_extraction_sha256": sha256(extraction),
        "dmrg_samples_source": str(samples.relative_to(ROOT)),
        "dmrg_samples_sha256": sha256(samples),
        "graph_metadata": graph_metadata,
        "selection_policy": "DMRG CSF coefficient-weighted transition graph mapped from Fiedler site order to canonical FCIDUMP orbitals; DMRG samples are not quantum proposals",
        "recovery_policy": "frequency-ranked measured support only",
        "shots_per_candidate": int(args.shots),
        "jcounts": [int(value) for value in args.jcounts],
        "gscales": [float(value) for value in args.gscales],
        "jscale": float(args.jscale),
        "ordering": args.ordering,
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
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate"]["candidate_id"], "states": row["state_metrics"]["state_count"], "unique": row["analysis"]["unique_valid_determinants"], "mixed": row["analysis"]["mixed_spin_valid_shots"], "K100": row["analysis"]["fixed_budget_variational"].get("100"), "K500": row["analysis"]["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
