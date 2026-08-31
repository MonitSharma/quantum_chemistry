"""Offline QSCI-CMP: frozen classical preselection plus quantum complement.

The "quantum" complement is an ideal first-order coherent sampler over the
remaining connected determinant space.  This deliberately isolates the
architecture question without provider calls: only sampled determinant
identities enter the classical projected solve.
"""
from __future__ import annotations

import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from pyscf.tools import fcidump
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--core-k", required=True, type=int)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--preselection-k", type=int, default=100)
    ap.add_argument("--seed", type=int, default=20260827)
    args = ap.parse_args()
    start = time.perf_counter()
    source = args.source_dir.resolve()
    compact = json.loads(args.core_json.read_text(encoding="utf-8"))
    row = next(x for x in compact["cores"] if int(x["k"]) == args.core_k)
    core = [Determinant(int(x["alpha"]), int(x["beta"])) for x in row["determinants"]]
    core_set = set(core)
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy"); eri = np.load(source / "final_eri.npy")
    ecore = float(inp.get("ECORE", 0.0)); norb = int(h1.shape[0]); sector = (core[0].alpha.bit_count(), core[0].beta.bit_count())
    hcc = build_hamiltonian_matrix(core, norb, h1, eri, ecore, nelec=sector)
    core_energy = float(np.linalg.eigvalsh(hcc)[0]); coeff = np.asarray(np.linalg.eigh(hcc)[1][:, 0], dtype=float)
    idx = {d: i for i, d in enumerate(core)}; g = {}
    for parent in core:
        for target in connected_determinants(parent, norb):
            if target in core_set: continue
            g[target] = g.get(target, 0.0) + joint_matrix_element(parent, target, norb, h1, eri, ecore) * float(coeff[idx[parent]])
    candidates = list(g)
    c = np.asarray([g[d] * g[d] for d in candidates])
    diag = np.asarray([_diagonal(d, norb, h1, eri, ecore) for d in candidates])
    u = c / np.maximum(np.abs(core_energy - diag), 1e-8)
    c_order = np.argsort(-c, kind="stable"); u_order = np.argsort(-u, kind="stable")
    p = [candidates[int(i)] for i in c_order[: min(args.preselection_k, len(candidates))]]
    p_set = set(p)
    complement = [d for d in candidates if d not in p_set]
    complement_w = np.asarray([max(g[d] * g[d], 0.0) for d in complement]); complement_w /= complement_w.sum()
    rng = np.random.default_rng(args.seed)

    def energy(extra):
        h = build_hamiltonian_matrix(core + list(extra), norb, h1, eri, ecore, nelec=sector)
        return float(np.linalg.eigvalsh(h)[0])

    e_p = energy(p); rows = []
    for budget in (100, 250, 500, 1000):
        n = min(budget, len(complement)); sample_ix = rng.choice(len(complement), size=n, replace=False, p=complement_w)
        q = [complement[int(i)] for i in sample_ix]
        e_union = energy(p + q)
        total = len(p) + len(q)
        classical = [candidates[int(i)] for i in u_order[: min(total, len(candidates))]]
        e_classical = energy(classical)
        rows.append({
            "quantum_budget": budget,
            "preselection_k": len(p),
            "unique_quantum_complement": len(set(q)),
            "preselection_energy_eh": e_p,
            "union_energy_eh": e_union,
            "quantum_incremental_gain_mha": (e_p - e_union) * 1000.0,
            "classical_same_total_energy_eh": e_classical,
            "classical_same_total_gain_mha": (core_energy - e_classical) * 1000.0,
            "union_minus_classical_energy_mha": (e_union - e_classical) * 1000.0,
            "complement_top_u_recall": float(len(set(q).intersection(set(candidates[int(i)] for i in u_order[:n]))) / max(n, 1)),
        })
    payload = {
        "status": "PASS",
        "architecture": "QSCI_CMP",
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
        "fcidump_sha256": hashlib.sha256((source / "input.fcidump").read_bytes()).hexdigest(),
        "core_k": args.core_k, "core_energy_eh": core_energy,
        "candidate_pool_size": len(candidates),
        "frozen_preselection": {"rule": "top coherent numerator C_a from frozen core", "k": len(p), "energy_eh": e_p},
        "quantum_complement_distribution": "P_FO proportional to |g_a|^2 on candidates outside frozen P",
        "results": rows,
        "interpretation": "QSCI_CMP_QUANTUM_COMPONENT_UNNECESSARY if frozen P leaves negligible incremental headroom; otherwise compare union against same-total classical space",
        "seed": args.seed, "wall_seconds": time.perf_counter() - start,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": payload["status"], "preselection_k": len(p), "rows": len(rows), "wall_seconds": payload["wall_seconds"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
