"""Classical residual-utility dry-run for a certified TrimCI state.

The candidate pool is deliberately drawn from determinants already present in
the larger certified state.  This is a retrospective classical control, not a
quantum or ML result.  The frozen core and every recovered subspace are solved
variationally with the project Slater--Condon Hamiltonian.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--core-k", type=int, default=100)
    parser.add_argument("--candidate-count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20260826)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    with np.load(out / "wavefunction.npz", allow_pickle=False) as data:
        alpha = np.asarray(data["alpha_bits"], dtype=np.uint64)
        beta = np.asarray(data["beta_bits"], dtype=np.uint64)
        coeff = np.asarray(data["coefficients"], dtype=float)
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    inp = fcidump.read(str(out / "input.fcidump"), verbose=0)
    h1 = np.load(out / "final_h1.npy")
    eri = np.load(out / "final_eri.npy")
    norb = int(result["wavefunction"]["n_orb"])
    dets = [Determinant(int(a[0]), int(b[0])) for a, b in zip(alpha, beta)]
    sector = (dets[0].alpha.bit_count(), dets[0].beta.bit_count())
    order = np.argsort(-np.abs(coeff) ** 2, kind="stable")
    core_idx = order[: min(args.core_k, len(order))]
    candidate_idx = order[min(args.core_k, len(order)) : min(args.core_k + args.candidate_count, len(order))]
    core = [dets[int(i)] for i in core_idx]
    candidates = [dets[int(i)] for i in candidate_idx]
    combined = core + candidates
    H = build_hamiltonian_matrix(combined, norb, h1, eri, float(inp.get("ECORE", 0.0)), nelec=sector)
    core_n = len(core)
    Hcc = H[:core_n, :core_n]
    core_vals, core_vecs = np.linalg.eigh(Hcc)
    core_energy = float(core_vals[0])
    c_core = core_vecs[:, 0]
    haa = np.diag(H)[core_n:]
    coupling = H[:core_n, core_n:].T @ c_core
    utility = np.abs(coupling) ** 2 / np.maximum(np.abs(core_energy - haa), 1e-8)
    coeff_mass = np.abs(coeff[candidate_idx]) ** 2
    rng = np.random.default_rng(args.seed)
    proposal_orders = {
        "strong_coefficient_control": np.argsort(-coeff_mass, kind="stable"),
        "residual_utility_control": np.argsort(-utility, kind="stable"),
        "random_control": rng.permutation(len(candidates)),
    }
    budgets = [b for b in (100, 250, 500, 1000) if b <= len(candidates)]
    proposals = {}
    for name, proposal_order in proposal_orders.items():
        rows = []
        for budget in budgets:
            selected = proposal_order[:budget]
            indices = np.concatenate([np.arange(core_n), core_n + selected])
            sub = H[np.ix_(indices, indices)]
            energy = float(np.linalg.eigvalsh(sub, UPLO="L")[0])
            rows.append({
                "budget": int(budget),
                "novel_determinants": int(budget),
                "novel_fraction": 1.0,
                "useful_novelty_sum": float(np.sum(utility[selected])),
                "energy_eh": energy,
                "delta_energy_vs_core_eh": energy - core_energy,
            })
        proposals[name] = rows
    payload = {
        "status": "PASS",
        "method": "classical_retrospective_residual_dry_run",
        "source_case_label": summary["case_label"],
        "fcidump_sha256": summary["fcidump_sha256"],
        "core_k": core_n,
        "candidate_pool_size": len(candidates),
        "core_energy_eh": core_energy,
        "full_reported_energy_eh": float(summary["reported_energy_eh"]),
        "full_replay_energy_eh": float(json.loads((out / "INDEPENDENT_REPLAY.json").read_text())["replay_energy_eh"]),
        "proposal_sources": ["strong_coefficient_control", "residual_utility_control", "random_control"],
        "budgets": budgets,
        "proposals": proposals,
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    path = out / "RA_BSQD_CLASSICAL_DRY_RUN.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PASS", "core_energy_eh": core_energy, "proposals": proposals}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
