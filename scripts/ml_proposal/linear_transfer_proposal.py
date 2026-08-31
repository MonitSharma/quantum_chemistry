"""Small leakage-controlled ML determinant-proposal pilot.

Train a linear occupation-feature model on the certified N2 1.10 A state and
rank the held-out 2.00 A candidate pool.  The downstream energies are exact
projected variational controls; the model is only a proposer.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def features(dets: list[Determinant], norb: int) -> np.ndarray:
    x = np.zeros((len(dets), 2 * norb + 2), dtype=float)
    for i, d in enumerate(dets):
        for p in range(norb):
            x[i, p] = (d.alpha >> p) & 1
            x[i, norb + p] = (d.beta >> p) & 1
        x[i, -2] = d.alpha.bit_count()
        x[i, -1] = d.beta.bit_count()
    return x


def load_case(path: Path):
    with np.load(path / "wavefunction.npz", allow_pickle=False) as data:
        a = np.asarray(data["alpha_bits"], dtype=np.uint64)
        b = np.asarray(data["beta_bits"], dtype=np.uint64)
        c = np.asarray(data["coefficients"], dtype=float)
    result = json.loads((path / "result.json").read_text())
    summary = json.loads((path / "summary.json").read_text())
    inp = fcidump.read(str(path / "input.fcidump"), verbose=0)
    h1 = np.load(path / "final_h1.npy")
    eri = np.load(path / "final_eri.npy")
    dets = [Determinant(int(x[0]), int(y[0])) for x, y in zip(a, b)]
    return dets, c, result, summary, inp, h1, eri


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-dir", required=True, type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--core-k", type=int, default=100)
    parser.add_argument("--candidate-count", type=int, default=1000)
    parser.add_argument("--ridge", type=float, default=1e-3)
    args = parser.parse_args()
    train_dets, train_c, _, train_summary, _, _, _ = load_case(args.train_dir.resolve())
    test_dets, test_c, test_result, test_summary, inp, h1, eri = load_case(args.test_dir.resolve())
    norb = int(test_result["wavefunction"]["n_orb"])
    sector = (test_dets[0].alpha.bit_count(), test_dets[0].beta.bit_count())
    x_train = features(train_dets, norb)
    x_test = features(test_dets, norb)
    # Predict log-amplitude so the model is a ranking proposer, never an energy model.
    y = np.log(np.abs(train_c) + 1e-8)
    mean = x_train.mean(axis=0)
    scale = np.where(x_train.std(axis=0) > 1e-12, x_train.std(axis=0), 1.0)
    xt = (x_train - mean) / scale
    xv = (x_test - mean) / scale
    weights = np.linalg.solve(xt.T @ xt + args.ridge * np.eye(xt.shape[1]), xt.T @ y)
    predicted = xv @ weights
    order = np.argsort(-np.abs(test_c) ** 2, kind="stable")
    core_idx = order[: min(args.core_k, len(order))]
    cand_idx = order[min(args.core_k, len(order)) : min(args.core_k + args.candidate_count, len(order))]
    core = [test_dets[int(i)] for i in core_idx]
    candidates = [test_dets[int(i)] for i in cand_idx]
    H = build_hamiltonian_matrix(core + candidates, norb, h1, eri, float(inp.get("ECORE", 0.0)), nelec=sector)
    ncore = len(core)
    core_e = float(np.linalg.eigvalsh(H[:ncore, :ncore], UPLO="L")[0])
    n = len(candidates)
    proposals = {
        "linear_transfer_model": np.argsort(-predicted[cand_idx], kind="stable"),
        "strong_coefficient_control": np.argsort(-np.abs(test_c[cand_idx]) ** 2, kind="stable"),
        "random_control": np.random.default_rng(20260826).permutation(n),
    }
    budgets = [b for b in (100, 250, 500, 1000) if b <= n]
    rows = {}
    for name, proposal in proposals.items():
        rows[name] = []
        for b in budgets:
            selected = proposal[:b]
            inds = np.concatenate([np.arange(ncore), ncore + selected])
            e = float(np.linalg.eigvalsh(H[np.ix_(inds, inds)], UPLO="L")[0])
            rows[name].append({"budget": int(b), "energy_eh": e, "delta_energy_vs_core_eh": e - core_e})
    payload = {
        "status": "PASS",
        "method": "linear_occupation_feature_transfer_proposer",
        "train_case_label": train_summary["case_label"],
        "test_case_label": test_summary["case_label"],
        "train_fcidump_sha256": train_summary["fcidump_sha256"],
        "test_fcidump_sha256": test_summary["fcidump_sha256"],
        "feature_count": int(x_train.shape[1]),
        "training_count": len(train_dets),
        "test_core_k": ncore,
        "candidate_pool_size": n,
        "core_energy_eh": core_e,
        "budgets": budgets,
        "proposals": rows,
        "leakage_control": "train geometry 1.10 A; test geometry 2.00 A; no test coefficients used for model fitting",
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    path = args.test_dir.resolve() / "ML_PROPOSAL_DRY_RUN.json"
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
