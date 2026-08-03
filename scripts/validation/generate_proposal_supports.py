"""Generate reproducible joint-determinant supports for overlap statistics."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import hash_determinant_set
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_asci_proposals,
    generate_denominator_proxy_proposals,
    generate_diagonal_connected_proposals,
    generate_hf_singles_doubles,
    generate_uniform_proposals,
)
from chemistry.budget_sqd.system import CanonicalSystem

KS = (25, 50, 100, 250, 500, 1000, 2000)


def main() -> None:
    system = CanonicalSystem.load(ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    common = {"norb": system.norb, "nelec": system.nelec, "h1e": system.h1e, "eri": system.eri, "ecore": system.ecore}
    makers = {
        "hf_singles_doubles_diagonal": lambda: generate_hf_singles_doubles(k_max=max(KS), ranking="diagonal", **common),
        "hf_coupling": lambda: generate_hf_singles_doubles(k_max=max(KS), ranking="abs_hf_coupling", **common),
        "mp2_proxy": lambda: generate_hf_singles_doubles(k_max=max(KS), ranking="mp2_proxy", **common),
        "diagonal_connected": lambda: generate_diagonal_connected_proposals(k_max=max(KS), **common),
        "denominator_proxy": lambda: generate_denominator_proxy_proposals(k_max=max(KS), **common),
        "asci": lambda: generate_asci_proposals(k_max=max(KS), n_iterations=1, search_size=2500, **common),
    }
    records = []

    def add(method: str, seed, proposal) -> None:
        records.append({
            "method": method,
            "seed": seed,
            "requested_K": max(KS),
            "returned_K": proposal.returned_k,
            "determinant_hash": proposal.determinant_hash,
            "determinants": [{"alpha": item.determinant.alpha, "beta": item.determinant.beta} for item in proposal.items],
            "warnings": proposal.warnings,
        })

    for method, maker in makers.items():
        add(method, None, maker())
    for seed in range(20):
        add("uniform", seed, generate_uniform_proposals(norb=system.norb, nelec=system.nelec, k_max=max(KS), seed=seed))
        add("hf_singles_doubles_random", seed, generate_hf_singles_doubles(k_max=max(KS), ranking="random", seed=seed, **common))

    output = ROOT / "results/budget_sqd_2fe2s/proposal_supports.json"
    output.write_text(json.dumps({"schema_version": 1, "target_K": list(KS), "records": records}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"records": len(records), "output": str(output)}))


if __name__ == "__main__":
    main()
