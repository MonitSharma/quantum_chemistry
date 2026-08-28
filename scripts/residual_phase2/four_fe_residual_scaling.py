"""Measure prospective 4Fe residual discovery from frozen coefficient cores."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump
from scipy.linalg import eigh

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_head() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def basis_hash(determinants: list[Determinant]) -> str:
    payload = "".join(f"{d.alpha}:{d.beta}\n" for d in determinants).encode()
    return hashlib.sha256(payload).hexdigest()


def persist_selection(path: Path, determinants: list[Determinant], coefficients: np.ndarray,
                      energy: float, method: str, core_k: int, budget: int,
                      hamiltonian: np.ndarray) -> None:
    residual = float(np.linalg.norm(hamiltonian @ coefficients - energy * coefficients))
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        alpha=np.asarray([d.alpha for d in determinants], dtype=np.uint64),
        beta=np.asarray([d.beta for d in determinants], dtype=np.uint64),
        coefficients=np.asarray(coefficients, dtype=np.float64),
        energy_eh=np.asarray(energy, dtype=np.float64),
        residual_norm=np.asarray(residual, dtype=np.float64),
        method=np.asarray(method),
        core_k=np.asarray(core_k, dtype=np.int64),
        budget=np.asarray(budget, dtype=np.int64),
        basis_hash=np.asarray(basis_hash(determinants)),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=20260827)
    ap.add_argument("--core-k", action="append", dest="core_ks", type=int,
                    help="Restrict the run to one or more core sizes; may be repeated.")
    ap.add_argument("--budget", type=int,
                    help="Restrict the run to one budget; intended for targeted reproduction.")
    ap.add_argument("--method", choices=("multireference_en_pt2", "hci_like", "random_connected"),
                    help="Restrict the run to one selector; intended for targeted reproduction.")
    ap.add_argument("--persist-selections", action="store_true",
                    help="Persist determinant/coefficient vectors for every budget result.")
    ap.add_argument("--selection-dir", type=Path,
                    help="Directory for persisted selection NPZ files.")
    ap.add_argument("--run-manifest", type=Path,
                    help="Write a completion/provenance manifest after the result is saved.")
    args = ap.parse_args()
    started_all = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    source = args.source_dir.resolve()
    core_payload = json.loads(args.core_json.read_text())
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    norb = h1.shape[0]
    ecore = float(inp.get("ECORE", 0.0))
    source_result = json.loads((source / "result.json").read_text())
    source_size = len(np.asarray(np.load(source / "coefficients.npy")))
    core_rows = core_payload["cores"]
    if args.core_ks is not None:
        requested = set(args.core_ks)
        core_rows = [row for row in core_rows if int(row["k"]) in requested]
        found = {int(row["k"]) for row in core_rows}
        missing = sorted(requested - found)
        if missing:
            raise ValueError(f"requested core sizes are absent from core JSON: {missing}")
    selection_dir = (args.selection_dir or (args.output.parent / f"{args.output.stem}_selections")).resolve()
    budgets = (args.budget,) if args.budget is not None else (100, 250, 500, 1000)
    if any(b <= 0 for b in budgets):
        raise ValueError("budget must be positive")
    methods = (args.method,) if args.method is not None else ("multireference_en_pt2", "hci_like", "random_connected")
    result = {"status": "PASS", "execution_git_commit": git_head(), "fcidump_sha256": sha256(source / "input.fcidump"), "source_basis_size": source_size, "cores": [], "core_filter": sorted(int(row["k"]) for row in core_rows), "budget_filter": list(budgets), "method_filter": list(methods), "selection_persistence": bool(args.persist_selections), "selection_dir": str(selection_dir) if args.persist_selections else None}
    rng = np.random.default_rng(args.seed)
    for core_row in core_rows:
        k = int(core_row["k"])
        core = [Determinant(int(d["alpha"]), int(d["beta"])) for d in core_row["determinants"]]
        core_set = set(core)
        core_index = {det: i for i, det in enumerate(core)}
        Hcc = build_hamiltonian_matrix(core, norb, h1, eri, ecore, nelec=(core[0].alpha.bit_count(), core[0].beta.bit_count()))
        core_energy = float(np.linalg.eigvalsh(Hcc)[0])
        c = np.asarray(np.linalg.eigh(Hcc)[1][:, 0], dtype=float)
        generation_started = time.perf_counter(); generation_cpu = time.process_time()
        g: dict[Determinant, float] = {}; max_hc: dict[Determinant, float] = {}; raw = 0
        rank_hist: dict[str, int] = {}
        for parent in core:
            for target in connected_determinants(parent, norb):
                raw += 1
                if target in core_set:
                    continue
                rank = (parent.alpha ^ target.alpha).bit_count() // 2 + (parent.beta ^ target.beta).bit_count() // 2
                rank_hist[str(rank)] = rank_hist.get(str(rank), 0) + 1
                value = joint_matrix_element(parent, target, norb, h1, eri, ecore)
                weighted = value * float(c[core_index[parent]])
                g[target] = g.get(target, 0.0) + weighted
                max_hc[target] = max(max_hc.get(target, 0.0), abs(weighted))
        generation_wall = time.perf_counter() - generation_started
        generation_cpu = time.process_time() - generation_cpu
        candidates = list(g)
        diag = {d: float(_diagonal(d, norb, h1, eri, ecore)) for d in candidates}
        en = {d: g[d] * g[d] / max(abs(core_energy - diag[d]), 1e-8) for d in candidates}
        hci = {d: max_hc[d] for d in candidates}
        all_orders = {"multireference_en_pt2": sorted(candidates, key=lambda d: (-en[d], d.alpha, d.beta)), "hci_like": sorted(candidates, key=lambda d: (-hci[d], d.alpha, d.beta)), "random_connected": [candidates[int(i)] for i in rng.permutation(len(candidates))]}
        orders = {method: all_orders[method] for method in methods}
        rows = []
        for method, order in orders.items():
            for budget in budgets:
                if budget > len(order):
                    raise ValueError(f"requested budget {budget} exceeds candidate count {len(order)} for K={k}")
                selected = order[:min(budget, len(order))]
                selected_basis = core + selected
                H = build_hamiltonian_matrix(selected_basis, norb, h1, eri, ecore, nelec=(core[0].alpha.bit_count(), core[0].beta.bit_count()))
                if args.persist_selections:
                    eigenvalues, eigenvectors = eigh(H, driver="evr", subset_by_index=[0, 0])
                    energy = float(eigenvalues[0])
                    coefficients = np.asarray(eigenvectors[:, 0], dtype=np.float64)
                else:
                    energy = float(np.linalg.eigvalsh(H)[0])
                    coefficients = None
                row = {"method": method, "budget": budget, "selected": len(selected), "basis_size": len(selected_basis), "energy_eh": energy, "delta_energy_eh": energy - core_energy, "gain_mha": (core_energy - energy) * 1000}
                if args.persist_selections:
                    artifact = selection_dir / f"core_k{k}_{method}_b{budget}.npz"
                    persist_selection(artifact, selected_basis, coefficients, energy, method, k, budget, H)
                    row.update({"selection_artifact": str(artifact), "selection_sha256": sha256(artifact), "basis_hash": basis_hash(selected_basis), "residual_norm": float(np.linalg.norm(H @ coefficients - energy * coefficients))})
                rows.append(row)
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["cores"].append({"k": k, "coefficient_mass": core_row["coefficient_mass"], "core_energy_eh": core_energy, "raw_generated_excitations": raw, "unique_external_candidates": len(candidates), "throughput_per_s": raw / max(generation_wall, 1e-12), "candidate_generation_wall_s": generation_wall, "candidate_generation_cpu_s": generation_cpu, "candidate_generation_cpu_hours": generation_cpu / 3600.0, "peak_rss_kb": rss, "numa_node": os.environ.get("NUMACTL_CMD", "unspecified"), "excitation_rank_distribution": rank_hist, "budget_results": rows})
    result["wall_seconds"] = time.perf_counter() - started_all
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.run_manifest is not None:
        manifest = {
            "job": "residual_scaling",
            "execution_sha": result["execution_git_commit"],
            "command": sys.argv,
            "started_utc": started_utc,
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "completion_status": result["status"],
            "output": str(args.output.resolve()),
            "output_sha256": sha256(args.output),
            "selection_persistence": result["selection_persistence"],
            "selection_dir": result["selection_dir"],
            "core_filter": result["core_filter"],
            "budget_filter": result["budget_filter"],
            "method_filter": result["method_filter"],
            "seed": args.seed,
            "wall_seconds": result["wall_seconds"],
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
        }
        args.run_manifest.parent.mkdir(parents=True, exist_ok=True)
        args.run_manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
