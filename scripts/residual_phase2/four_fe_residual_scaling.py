"""Measure prospective 4Fe residual discovery from frozen coefficient cores."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import subprocess
import time
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=20260827)
    args = ap.parse_args()
    started_all = time.perf_counter()
    source = args.source_dir.resolve()
    core_payload = json.loads(args.core_json.read_text())
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    norb = h1.shape[0]
    ecore = float(inp.get("ECORE", 0.0))
    source_result = json.loads((source / "result.json").read_text())
    source_size = len(np.asarray(np.load(source / "coefficients.npy")))
    result = {"status": "PASS", "execution_git_commit": git_head(), "fcidump_sha256": sha256(source / "input.fcidump"), "source_basis_size": source_size, "cores": []}
    rng = np.random.default_rng(args.seed)
    for core_row in core_payload["cores"]:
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
        orders = {"multireference_en_pt2": sorted(candidates, key=lambda d: (-en[d], d.alpha, d.beta)), "hci_like": sorted(candidates, key=lambda d: (-hci[d], d.alpha, d.beta)), "random_connected": [candidates[int(i)] for i in rng.permutation(len(candidates))]}
        rows = []
        for method, order in orders.items():
            for budget in (100, 250, 500, 1000):
                selected = order[:min(budget, len(order))]
                H = build_hamiltonian_matrix(core + selected, norb, h1, eri, ecore, nelec=(core[0].alpha.bit_count(), core[0].beta.bit_count()))
                energy = float(np.linalg.eigvalsh(H)[0])
                rows.append({"method": method, "budget": budget, "selected": len(selected), "energy_eh": energy, "delta_energy_eh": energy - core_energy, "gain_mha": (core_energy - energy) * 1000})
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["cores"].append({"k": k, "coefficient_mass": core_row["coefficient_mass"], "core_energy_eh": core_energy, "raw_generated_excitations": raw, "unique_external_candidates": len(candidates), "throughput_per_s": raw / max(generation_wall, 1e-12), "candidate_generation_wall_s": generation_wall, "candidate_generation_cpu_s": generation_cpu, "candidate_generation_cpu_hours": generation_cpu / 3600.0, "peak_rss_kb": rss, "numa_node": os.environ.get("NUMACTL_CMD", "unspecified"), "excitation_rank_distribution": rank_hist, "budget_results": rows})
    result["wall_seconds"] = time.perf_counter() - started_all
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
