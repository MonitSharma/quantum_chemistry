"""Screen two geometry-defined cross-spin Jastrow architectures locally.

The circuit designs are independent of the public Davidson support and use
only the frozen generation-2 Givens layer plus deterministic orbital pairing.
This is a zero-HQC sampler diagnostic, not an emulator or physical campaign.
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
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_screen.json"
SHOTS = 1000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base() -> dict:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    return next(row for row in payload["candidates"] if row["candidate_id"] == "generation_2_hybrid_angle_3")


def make_specs(base: dict, scale: float, geometry: str = "all") -> list[CorrelatedSamplerSpec]:
    g_edges = tuple(tuple(int(x) for x in edge) for edge in base["graph_edges"])
    g_angles = tuple(float(x) for x in base["parameters"])
    geometries = {
        "onsite_cross_spin_j20": [(i, NORB + i) for i in range(NORB)],
        "shifted_cross_spin_j20": [(i, NORB + ((i + 1) % NORB)) for i in range(NORB)],
    }
    specs = []
    selected = geometries if geometry == "all" else {geometry: geometries[geometry]}
    for candidate_id, edges in selected.items():
        specs.append(CorrelatedSamplerSpec(
            candidate_id=f"b5_{candidate_id}_L2_S{scale:g}_LUCJ",
            g1_edges=g_edges,
            g1_angles=g_angles,
            jastrow_edges=tuple(edges),
            jastrow_angles=tuple(0.18 * scale for _ in edges),
            g2_edges=g_edges,
            g2_angles=g_angles,
            seed=20260814,
            jastrow_layers=2,
            ordering="lucj_u_j_u_dagger",
            source_artifacts=(str(BASE.relative_to(ROOT)),),
            rationale="geometry-defined 20-edge cross-spin Jastrow architecture; no guided-support determinant or coefficient enters design",
        ))
    return specs


def analyze(spec: CorrelatedSamplerSpec, rows: np.ndarray, h1e, eri, ecore) -> dict:
    dets = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in dets if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if len(valid) else ([], {})
    hf = get_hf_determinant(*NELEC)
    rank_counts: dict[str, int] = {}
    mixed_spin_shots = 0
    for det in valid:
        key = str(det.excitation_rank(hf))
        rank_counts[key] = rank_counts.get(key, 0) + 1
        mixed_spin_shots += int(det.alpha != hf.alpha and det.beta != hf.beta)
    fixed = {}
    for k in (100, 500):
        if len(ordering) >= k:
            projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {
                "energy_Eh": float(projection.variational_energy),
                "residual_norm": float(projection.residual_norm),
                "converged": bool(projection.converged),
            }
        else:
            fixed[str(k)] = {"status": "support_shortfall"}
    return {
        "candidate": spec.manifest(),
        "resource_metrics": resource_metrics(spec),
        "sector_metrics": sector_counts(rows),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": mixed_spin_shots,
        "excitation_rank_counts_over_valid": rank_counts,
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=SHOTS)
    parser.add_argument("--scale", type=float, default=4.0)
    parser.add_argument("--max-bond", type=int, default=256)
    parser.add_argument("--geometry", choices=("all", "onsite_cross_spin_j20", "shifted_cross_spin_j20"), default="all", help="run all geometries or one bounded candidate")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.scale <= 0 or args.max_bond <= 0:
        parser.error("shots, scale, and max-bond must be positive")
    base = load_base()
    h1e, eri, ecore = load_integrals()
    rows_by_candidate = {}
    results = []
    for index, spec in enumerate(make_specs(base, args.scale, args.geometry)):
        started = time.perf_counter()
        rows = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260814 + index)
        rows_by_candidate[spec.candidate_id] = rows
        result = analyze(spec, rows, h1e, eri, ecore)
        result["wall_time_s"] = time.perf_counter() - started
        results.append(result)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    np.savez_compressed(output.with_suffix(".npz"), **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_CROSS_SPIN_ARCHITECTURE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": args.shots,
        "geometry_selection": args.geometry,
        "backend": "cudaq_tensornet_direct",
        "max_bond_dimension": args.max_bond,
        "architecture_policy": "geometry-defined cross-spin pairings only; public Davidson support is not used in construction or recovery",
        "source_artifacts": [str(BASE.relative_to(ROOT))],
        "source_hashes": {str(BASE.relative_to(ROOT)): sha256(BASE)},
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = max((row for row in results if "500" in row["fixed_budget_variational"] and "energy_Eh" in row["fixed_budget_variational"]["500"]), key=lambda row: row["fixed_budget_variational"]["500"]["energy_Eh"], default=None)
    summary = [{"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "K500": row["fixed_budget_variational"].get("500")} for row in results]
    print(json.dumps({"status": payload["status"], "results": summary, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
