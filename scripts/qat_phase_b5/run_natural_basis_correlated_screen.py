"""Screen a natural-orbital correlated sampler with zero HQC.

The public Davidson natural-orbital FCIDUMP is used only as an explicitly
hash-linked orbital representation.  No public Davidson determinants or
coefficients enter circuit construction, sample ranking, or recovery.  The
sampled determinants are recovered against the exact public natural-basis
Hamiltonian, whose energy is identical to the canonical Hamiltonian under the
validated orbital transformation.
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

from chemistry.budget_sqd.correlated_sampler import (
    CorrelatedSamplerSpec,
    resource_metrics,
    sample_with_cudaq_direct_tensornet,
    sector_counts,
)
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

NORB = 20
NELEC = (15, 15)
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_basis_correlated_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_fcidump(path: Path) -> tuple[np.ndarray, np.ndarray, float]:
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    parsed = fcidump.read(str(path))
    h1e = np.asarray(parsed.get("H1", parsed.get("h1e")), dtype=float)
    eri_raw = np.asarray(parsed.get("H2", parsed.get("h2e")), dtype=float)
    eri = np.asarray(ao2mo.restore(1, eri_raw, NORB), dtype=float)
    ecore = float(parsed.get("ecore", parsed.get("ECORE", 0.0)))
    return h1e, eri, ecore


def spatial_weights(eri: np.ndarray) -> dict[tuple[int, int], float]:
    pairs = [(p, q) for p in range(NORB) for q in range(p + 1, NORB)]
    # This is a basis-local two-electron coupling proxy, not a target-state
    # coefficient proxy.  It is used only to define a deterministic sparse
    # orbital graph in the natural representation.
    return {
        (p, q): float(np.sum(np.abs(eri[p, q, :, :])) + np.sum(np.abs(eri[p, :, q, :])) )
        for p, q in pairs
    }


def normalize(values: list[float]) -> list[float]:
    array = np.asarray(values, dtype=float)
    lo, hi = float(np.min(array)), float(np.max(array))
    if hi - lo < 1e-15:
        return [1.0] * len(array)
    return ((array - lo) / (hi - lo)).tolist()


def kruskal(weights: dict[tuple[int, int], float]) -> list[tuple[int, int]]:
    parent = list(range(NORB))

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    result: list[tuple[int, int]] = []
    for _, p, q in sorted((-weight, p, q) for (p, q), weight in weights.items()):
        rp, rq = find(p), find(q)
        if rp == rq:
            continue
        parent[rp] = rq
        result.append((p, q))
        if len(result) == NORB - 1:
            break
    return sorted(result)


def make_spec(
    candidate_id: str,
    graph_edges: list[tuple[int, int]],
    jastrow_spatial_edges: list[tuple[int, int]],
    weights: dict[tuple[int, int], float],
    jastrow_mode: str,
    jastrow_scale: float,
    layers: int,
    fcidump: Path,
) -> CorrelatedSamplerSpec:
    graph_values = normalize([weights[edge] for edge in graph_edges])
    g_edges = tuple([(p, q) for p, q in graph_edges] + [(NORB + p, NORB + q) for p, q in graph_edges])
    g_angles = tuple(float(0.14 * (0.25 + 0.75 * value)) for value in graph_values for _ in (0, 1))
    j_edges: list[tuple[int, int]] = []
    if jastrow_mode in {"cross", "combined"}:
        j_edges.extend((p, NORB + q) for p, q in jastrow_spatial_edges)
    if jastrow_mode == "combined":
        j_edges.extend((p, q) for p, q in jastrow_spatial_edges)
        j_edges.extend((NORB + p, NORB + q) for p, q in jastrow_spatial_edges)
    j_values = normalize([weights[edge] for edge in jastrow_spatial_edges])
    j_angles = tuple(float(jastrow_scale * (0.5 + 0.5 * value)) for value in j_values for _ in range(1 if jastrow_mode == "cross" else 3))
    return CorrelatedSamplerSpec(
        candidate_id=candidate_id,
        g1_edges=g_edges,
        g1_angles=g_angles,
        jastrow_edges=tuple(j_edges),
        jastrow_angles=j_angles,
        g2_edges=g_edges,
        g2_angles=g_angles,
        seed=20260815,
        jastrow_layers=layers,
        ordering="lucj_u_j_u_dagger",
        source_artifacts=(str(fcidump.relative_to(ROOT)),),
        rationale="natural-basis sparse two-electron coupling graph; no public determinant or coefficient used",
    )


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical_rows = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical_rows, nelec=NELEC) if valid else ([], {})
    hf = get_hf_determinant(*NELEC)
    rank_counts: dict[str, int] = {}
    mixed_spin = 0
    for det in valid:
        key = str(det.excitation_rank(hf))
        rank_counts[key] = rank_counts.get(key, 0) + 1
        mixed_spin += int(det.alpha != hf.alpha and det.beta != hf.beta)
    fixed: dict[str, dict] = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
            continue
        projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
        fixed[str(k)] = {
            "energy_Eh": float(projection.variational_energy),
            "residual_norm": float(projection.residual_norm),
            "converged": bool(projection.converged),
        }
    return {
        "candidate": spec.manifest(),
        "resource_metrics": resource_metrics(spec),
        "sector_metrics": sector_counts(rows),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": mixed_spin,
        "excitation_rank_counts_over_valid": rank_counts,
        "ranking": ranking,
        "fixed_budget_variational": fixed,
        "proposal_hash": ordered_determinant_hash(ordering),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--max-bond", type=int, default=256)
    args = parser.parse_args()
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if not fcidump.exists() or args.shots <= 0:
        raise FileNotFoundError("natural FCIDUMP is required and shots must be positive")
    h1e, eri, ecore = load_fcidump(fcidump)
    weights = spatial_weights(eri)
    ranked = sorted(weights, key=lambda edge: (-weights[edge], edge))
    graph_edges = kruskal(weights)
    candidates = [
        make_spec("natural_cross_j8_l2_s0p75", graph_edges, ranked[:8], weights, "cross", 0.75, 2, fcidump),
        make_spec("natural_cross_j16_l2_s0p50", graph_edges, ranked[:16], weights, "cross", 0.50, 2, fcidump),
        make_spec("natural_combined_j8_l1_s0p50", graph_edges, ranked[:8], weights, "combined", 0.50, 1, fcidump),
    ]
    results = []
    arrays = {}
    started_all = time.perf_counter()
    for index, spec in enumerate(candidates):
        started = time.perf_counter()
        rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260815 + index)
        arrays[spec.candidate_id] = rows
        row = analyze(spec, rows, h1e, eri, ecore)
        row["wall_time_s"] = time.perf_counter() - started
        results.append(row)
    npz_path = output.with_suffix(".npz")
    np.savez_compressed(npz_path, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_NATURAL_BASIS_CORRELATED_SCREEN",
        "system": "2fe_2s_30e_20o",
        "basis": "public Davidson natural-orbital representation",
        "fcidump_source": str(fcidump.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump),
        "source_policy": "natural orbital basis only; no public Davidson determinant or coefficient is used in circuit construction, ranking, or recovery",
        "shots_per_candidate": args.shots,
        "backend": "cudaq_tensornet_direct",
        "max_bond_dimension": args.max_bond,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "sample_archive": str(npz_path.relative_to(ROOT)),
        "results": results,
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "K100": row["fixed_budget_variational"].get("100"), "K500": row["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
