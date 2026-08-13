"""Screen larger natural target-graph Jastrow supports with a sparse simulator."""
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

from chemistry.budget_sqd.correlated_sampler import CorrelatedSamplerSpec
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens as sparse_apply_givens, apply_jastrow as sparse_apply_jastrow
from scripts.qat_phase_b5.run_natural_target_graph_screen import load_fcidump, load_support, target_graph, specs

DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_sparse_jcount_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sparse_sample(spec: CorrelatedSamplerSpec, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(spec.g1_edges, spec.g1_angles):
        state = sparse_apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    for _ in range(spec.jastrow_layers):
        state = sparse_apply_jastrow(state, [list(edge) for edge in spec.jastrow_edges], list(spec.jastrow_angles))
    for edge, theta in zip(spec.g2_edges, spec.g2_angles):
        state = sparse_apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    probabilities /= norm
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {"state_count": len(keys), "state_norm": norm, "max_probability": float(probabilities.max())}


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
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
    return {"unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "fixed_budget_variational": fixed, "ranking": ranking}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--gscale", type=float, default=0.48)
    parser.add_argument("--jcounts", nargs="+", type=int, default=[8, 16, 32, 64])
    parser.add_argument("--jscales", nargs="+", type=float, default=[0.50, 0.70, 1.00])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.gscale <= 0 or args.max_states <= 0 or any(x <= 0 for x in args.jcounts + args.jscales):
        parser.error("shots, gscale, jcounts, jscales, and max-states must be positive")
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support = args.support if args.support.is_absolute() else ROOT / args.support
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    rows_by_candidate, results = {}, []
    started_all = time.perf_counter()
    for jcount in args.jcounts:
        graph, j_pairs, graph_meta = target_graph(support_rows[:256], int(jcount))
        graph_meta["graph_edges"] = [list(edge) for edge in graph]
        graph_meta["jastrow_spatial_pairs"] = [list(edge) for edge in j_pairs]
        for jscale in args.jscales:
            spec = specs(graph, j_pairs, graph_meta, fcidump, [args.gscale], float(jscale), "g_j_g", 2)[0]
            started = time.perf_counter()
            rows, state_metrics = sparse_sample(spec, args.shots, 20260821 + len(results), args.max_states)
            rows_by_candidate[spec.candidate_id + f"_S{jscale:g}"] = rows
            results.append({"candidate": spec.manifest(), "jcount": int(jcount), "jscale": float(jscale), "state_metrics": state_metrics, "analysis": analyze(rows, h1e, eri, ecore), "wall_time_s": time.perf_counter() - started})
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_NATURAL_TARGET_GRAPH_SPARSE_JCOUNT_SCREEN", "system": "2fe_2s_30e_20o", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "support_source": str(support.relative_to(ROOT)), "support_sha256": sha256(support), "selection_policy": "first 256 public natural support rows used only to derive spatial and cross-spin graph edges; no public determinant is appended", "recovery_policy": "frequency-ranked measured support only", "shots_per_candidate": int(args.shots), "gscale": float(args.gscale), "jcounts": [int(x) for x in args.jcounts], "jscales": [float(x) for x in args.jscales], "backend": "exact sparse fixed-sector determinant rotation", "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "raw_sample_archive": str(archive.relative_to(ROOT)), "results": results, "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"jcount": r["jcount"], "jscale": r["jscale"], "states": r["state_metrics"]["state_count"], "unique": r["analysis"]["unique_valid_determinants"], "mixed": r["analysis"]["mixed_spin_valid_shots"], "K100": r["analysis"]["fixed_budget_variational"].get("100"), "K500": r["analysis"]["fixed_budget_variational"].get("500")} for r in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
