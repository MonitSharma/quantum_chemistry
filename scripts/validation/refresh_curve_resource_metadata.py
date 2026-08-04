"""Refresh resource metadata for an existing certified E(K) curve package.

This intentionally does not recompute or replace certified eigenvalues.  It
reconstructs each frozen proposal list from its recorded method/seed, builds
the corresponding projected Hamiltonian once, and records exact nonzero counts
plus measured Python allocation for that metadata pass.  The original energy,
residual, and determinant-hash fields remain untouched.
"""
from __future__ import annotations

import csv
import json
import sys
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_asci_proposals, generate_denominator_proxy_proposals,
    generate_diagonal_connected_proposals, generate_hf_singles_doubles,
    generate_uniform_proposals,
)

OUT = Path("results/budget_sqd_2fe2s")
KS = (25, 50, 100, 250, 500, 1000, 2000)


def main() -> int:
    system = CanonicalSystem.load("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    rows = list(csv.DictReader((OUT / "classical_ek_curves.csv").open(newline="", encoding="utf-8")))
    common = dict(norb=system.norb, nelec=system.nelec, h1e=system.h1e,
                 eri=system.eri, ecore=system.ecore)
    cache = {}

    def proposal(method: str, seed: int | None):
        key = (method, seed)
        if key in cache:
            return cache[key]
        if method == "uniform":
            result = generate_uniform_proposals(k_max=max(KS), seed=int(seed), norb=20, nelec=system.nelec)
        elif method == "hf_singles_doubles_random":
            result = generate_hf_singles_doubles(k_max=max(KS), ranking="random", seed=int(seed), **common)
        elif method == "hf_singles_doubles_diagonal":
            result = generate_hf_singles_doubles(k_max=max(KS), ranking="diagonal", **common)
        elif method == "hf_coupling":
            result = generate_hf_singles_doubles(k_max=max(KS), ranking="abs_hf_coupling", **common)
        elif method == "mp2_proxy":
            result = generate_hf_singles_doubles(k_max=max(KS), ranking="mp2_proxy", **common)
        elif method == "diagonal_connected":
            result = generate_diagonal_connected_proposals(k_max=max(KS), **common)
        elif method == "denominator_proxy":
            result = generate_denominator_proxy_proposals(k_max=max(KS), **common)
        elif method == "asci":
            result = generate_asci_proposals(k_max=max(KS), n_iterations=1, search_size=2500, **common)
        else:
            raise ValueError(f"unsupported curve method: {method}")
        cache[key] = result
        return result

    for method in sorted({row["method"] for row in rows}):
        seeds = sorted({None if row["seed"] in ("", "None") else int(row["seed"])
                        for row in rows if row["method"] == method}, key=lambda x: -1 if x is None else x)
        for seed in seeds:
            prop = proposal(method, seed)
            dets = [item.determinant for item in prop.items[:max(KS)]]
            tracemalloc.start()
            matrix = build_hamiltonian_matrix(dets, system.norb, system.h1e, system.eri, system.ecore)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            nonzeros = {k: int((matrix[:k, :k] != 0).sum()) for k in KS}
            for row in rows:
                row_seed = None if row["seed"] in ("", "None") else int(row["seed"])
                if row["method"] == method and row_seed == seed:
                    k = int(row["K"])
                    row["nonzero_count"] = nonzeros[k]
                    row["peak_python_allocated_bytes"] = int(peak)
                    row["resource_metadata_source"] = "frozen_proposal_hamiltonian_refresh"

    fields = sorted({key for row in rows for key in row})
    with (OUT / "classical_ek_curves.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    (OUT / "classical_ek_curves.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "rows": len(rows), "methods": len(cache),
                      "metadata_source": "frozen_proposal_hamiltonian_refresh"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
