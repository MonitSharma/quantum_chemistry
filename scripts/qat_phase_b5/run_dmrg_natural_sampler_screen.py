"""Screen a correlation-ranked G-J-G sampler in a DMRG natural-orbital basis.

The partial SU(2) MPS one-RDM supplies a basis rotation and orbital-occupation
diagnostic only.  The canonical Hamiltonian is transformed with the same
orthogonal rotation before any variational recovery.  DMRG configurations are
not appended to samples or recovery, and the partial MPS is not treated as a
converged energy reference.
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
DEFAULT_ONE_RDM = ROOT / "results/qat_phase_b5_2fe2s/dmrg/one_pdm.npy"
DEFAULT_EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_natural_sampler_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def transform_integrals(h1e: np.ndarray, eri: np.ndarray, one_rdm_path: Path, extraction_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    one_site = np.asarray(np.load(one_rdm_path), dtype=float)
    extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    ordering = np.asarray(extraction["ordering_indices"], dtype=int)
    if one_site.shape != (NORB, NORB) or ordering.shape != (NORB,) or not np.array_equal(np.sort(ordering), np.arange(NORB)):
        raise ValueError("DMRG one-RDM or orbital ordering has invalid shape")
    # Move the site-ordered one-RDM into the canonical FCIDUMP orbital basis.
    one_canonical = np.zeros_like(one_site)
    one_canonical[np.ix_(ordering, ordering)] = one_site
    occupations, vectors = np.linalg.eigh(0.5 * (one_canonical + one_canonical.T))
    order = np.argsort(occupations)[::-1]
    occupations = occupations[order]
    rotation = vectors[:, order]
    h_new = np.real_if_close(rotation.T @ h1e @ rotation).real
    eri_new = np.einsum("pa,qb,rc,sd,pqrs->abcd", rotation, rotation, rotation, rotation, eri, optimize=True)
    eri_new = np.real_if_close(eri_new).real
    return h_new, eri_new, occupations, {
        "one_rdm_source_sha256": sha256(one_rdm_path),
        "extraction_source_sha256": sha256(extraction_path),
        "ordering_indices_site_to_canonical": ordering.tolist(),
        "natural_occupations_descending": [float(value) for value in occupations],
        "rotation": rotation.tolist(),
        "rotation_orthogonality_residual": float(np.linalg.norm(rotation.T @ rotation - np.eye(NORB))),
        "basis_warning": "The source MPS is partial/non-converged; this rotation is a local diagnostic, not a converged natural-orbital reference.",
    }


def correlation_edges(eri: np.ndarray, max_edges: int) -> list[tuple[int, int, float]]:
    scores = []
    for i in range(NOCC):
        for a in range(NOCC, NORB):
            values = [2.0 * eri[i, a, j, b] - eri[i, b, j, a] for j in range(NOCC) for b in range(NOCC, NORB)]
            scores.append((i, a, float(np.linalg.norm(values))))
    scores.sort(key=lambda row: (-row[2], row[0], row[1]))
    return scores[:max_edges]


def make_spec(edges: list[tuple[int, int, float]], jcount: int, gscale: float, jscale: float) -> CorrelatedSamplerSpec:
    selected = edges[:19]
    top = max(row[2] for row in selected) or 1.0
    spatial_angles = [float(gscale * (0.35 + 0.65 * score / top)) for _, _, score in selected]
    g_edges = tuple([(i, a) for i, a, _ in selected] + [(NORB + i, NORB + a) for i, a, _ in selected])
    g_angles = tuple(spatial_angles + spatial_angles)
    j_selected = edges[:jcount]
    j_edges = tuple((i, NORB + a) for i, a, _ in j_selected)
    j_angles = tuple(float(jscale * (0.35 + 0.65 * score / top)) for _, _, score in j_selected)
    return CorrelatedSamplerSpec(
        candidate_id=f"dmrg_natural_g_j_g_J{jcount}_G{gscale:g}_S{jscale:g}",
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=j_edges,
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260824,
        ordering="g_j_g",
        source_artifacts=(str(DEFAULT_ONE_RDM.relative_to(ROOT)), str(DEFAULT_EXTRACTION.relative_to(ROOT)), str(DEFAULT_FCIDUMP.relative_to(ROOT))),
        rationale="partial-DMRG natural-orbital rotation and transformed-Hamiltonian correlation-ranked occupied-virtual graph",
    )


def sample(spec: CorrelatedSamplerSpec, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state = {(HF, HF): 1.0 + 0.0j}
    for edge, angle in zip(spec.g1_edges, spec.g1_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
    state = apply_jastrow(state, [list(edge) for edge in spec.jastrow_edges], list(spec.jastrow_angles))
    for edge, angle in zip(spec.g2_edges, spec.g2_angles):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(angle), max_states)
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
    parser.add_argument("--one-rdm", type=Path, default=DEFAULT_ONE_RDM)
    parser.add_argument("--extraction", type=Path, default=DEFAULT_EXTRACTION)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--jcounts", nargs="+", type=int, default=[8, 16])
    parser.add_argument("--gscales", nargs="+", type=float, default=[0.18, 0.30, 0.42])
    parser.add_argument("--jscale", type=float, default=0.18)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or args.jscale <= 0 or any(value <= 0 for value in args.jcounts + args.gscales):
        parser.error("shots, jcounts, gscales, jscale, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    one_rdm = args.one_rdm if args.one_rdm.is_absolute() else ROOT / args.one_rdm
    extraction = args.extraction if args.extraction.is_absolute() else ROOT / args.extraction
    h1e, eri, ecore = load_fcidump(fcidump)
    natural_h1e, natural_eri, occupations, basis_metadata = transform_integrals(h1e, eri, one_rdm, extraction)
    edges = correlation_edges(natural_eri, max(max(args.jcounts), 19))
    results = []
    rows_by_candidate = {}
    started_all = time.perf_counter()
    for jcount in args.jcounts:
        for gscale in args.gscales:
            spec = make_spec(edges, int(jcount), float(gscale), float(args.jscale))
            started = time.perf_counter()
            rows, state_metrics = sample(spec, args.shots, 20260824 + len(results), args.max_states)
            rows_by_candidate[spec.candidate_id] = rows
            results.append({"candidate": spec.manifest(), "resource_metrics": resource_metrics(spec), "state_metrics": state_metrics, "analysis": analyze(rows, natural_h1e, natural_eri, ecore), "wall_time_s": time.perf_counter() - started})
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DMRG_NATURAL_SAMPLER_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "one_rdm_source": str(one_rdm.relative_to(ROOT)),
        "extraction_source": str(extraction.relative_to(ROOT)),
        "basis_metadata": basis_metadata,
        "natural_orbital_correlation_edges": [{"left": int(i), "right": int(a), "score": float(score)} for i, a, score in edges],
        "selection_policy": "partial-DMRG one-RDM defines basis; transformed-Hamiltonian coupling norm defines occupied-virtual graph; no DMRG determinants are appended",
        "recovery_policy": "frequency-ranked measured support only in the DMRG natural basis",
        "shots_per_candidate": int(args.shots),
        "jcounts": [int(value) for value in args.jcounts],
        "gscales": [float(value) for value in args.gscales],
        "jscale": float(args.jscale),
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
