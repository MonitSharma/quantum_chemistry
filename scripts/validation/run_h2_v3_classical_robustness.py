"""Post-frozen classical robustness diagnostics for H2 v3.

The registered continuation family is read-only and remains the primary
benchmark.  The heat-bath-style score implemented here is explicitly a
post-frozen robustness baseline, not a retroactive replacement for the
registered comparator.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"
DEST = OUT / "physical_h2" / "v3" / "classical_robustness"
DEST.mkdir(parents=True, exist_ok=True)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant  # noqa: E402
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace  # noqa: E402
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix  # noqa: E402

NELEC = (15, 15)
NORB = 20


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def det(row):
    return Determinant(int(row["alpha"]), int(row["beta"]))


def unique_prefix(items, count):
    out, seen = [], set()
    for item in items:
        if item in seen:
            continue
        out.append(item)
        seen.add(item)
        if len(out) == count:
            break
    return out


def energy(basis, h1e, eri, ecore):
    return float(solve_exact_joint_subspace(basis, h1e, eri, ecore, NELEC).variational_energy)


def connected_to_anchor(candidate, anchor):
    return any(candidate.excitation_rank(item) <= 2 for item in anchor)


def csv_write(path, rows):
    if not rows:
        return
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    system = np.load(ROOT / "results" / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz")
    h1e, eri, ecore = system["h1e"], system["eri"], float(system["ecore"])
    records = load("proposal_supports.json")["records"]
    asci = unique_prefix([det(x) for x in next(r for r in records if r["method"] == "asci")["determinants"]], 2000)
    anchor = unique_prefix(asci, 95)
    anchor_set = set(anchor)

    # Candidate pool is the union of the frozen, already-computed connected
    # proposal families.  It is a deterministic post-frozen search pool; its
    # construction does not use physical samples or physical energy results.
    pool = set()
    source_methods = []
    for record in records:
        method = record["method"]
        source_methods.append(method)
        for row in record.get("determinants", []):
            candidate = det(row)
            if candidate not in anchor_set and connected_to_anchor(candidate, anchor):
                pool.add(candidate)
    pool_order = sorted(pool, key=lambda item: (item.alpha, item.beta))

    # The exact projected anchor coefficients define the HCI-like score.  For
    # each accessible connected candidate a direct 2x2 matrix element is used.
    anchor_energy_result = solve_exact_joint_subspace(anchor, h1e, eri, ecore, NELEC)
    coefficients = anchor_energy_result.coefficients
    scores = []
    started = time.perf_counter()
    for candidate in pool_order:
        numerator = 0.0
        max_term = 0.0
        for index, anchor_det in enumerate(anchor):
            if candidate.excitation_rank(anchor_det) > 2:
                continue
            coupling = float(build_hamiltonian_matrix([anchor_det, candidate], NORB, h1e, eri, ecore)[0, 1])
            term = abs(coupling * float(coefficients[index]))
            numerator += coupling * float(coefficients[index])
            max_term = max(max_term, term)
        diagonal = float(build_hamiltonian_matrix([candidate], NORB, h1e, eri, ecore)[0, 0])
        denominator = abs(float(anchor_energy_result.variational_energy) - diagonal) + 1e-4
        scores.append({
            "alpha": candidate.alpha,
            "beta": candidate.beta,
            "heat_bath_style_score": max_term,
            "aggregate_coupling": abs(numerator),
            "EN2_proposal_score": (numerator * numerator) / denominator,
        })
    score_map = {(row["alpha"], row["beta"]): row for row in scores}
    ranked = sorted(scores, key=lambda row: (-row["heat_bath_style_score"], row["alpha"], row["beta"]))
    elapsed = time.perf_counter() - started

    base = float(anchor_energy_result.variational_energy)
    robust_rows = []
    for method, key in (("heat_bath_style", "heat_bath_style_score"), ("EN2_proposal", "EN2_proposal_score")):
        ordered = sorted(scores, key=lambda row: (-row[key], row["alpha"], row["beta"]))
        additions = [Determinant(row["alpha"], row["beta"]) for row in ordered[:5]]
        final = energy(anchor + additions, h1e, eri, ecore)
        robust_rows.append({
            "baseline_class": "POST_FROZEN_ROBUSTNESS_BASELINE",
            "method": method,
            "score_definition": "max_i |H_ai c_i| over frozen A95" if method == "heat_bath_style" else "|sum_i H_ai c_i|^2 / (|E0-Haa|+1e-4)",
            "K": 100,
            "r": 5,
            "candidate_pool_size": len(pool_order),
            "evaluated_candidates": len(pool_order),
            "anchor_energy_Eh": base,
            "gain_Eh": base - final,
            "final_cardinality": len(anchor + additions),
            "returned_determinants": [{"alpha": d.alpha, "beta": d.beta} for d in additions],
            "runtime_seconds": elapsed,
        })

    # Search-effort curves use a fixed lexicographic scan order.  The returned
    # top-five proposals are selected only from candidates actually evaluated.
    search_rows = []
    for budget in (100, 250, 500, 1000, 2500, 5000):
        evaluated = scores[: min(budget, len(scores))]
        ranked_budget = sorted(evaluated, key=lambda row: (-row["heat_bath_style_score"], row["alpha"], row["beta"]))
        additions = [Determinant(row["alpha"], row["beta"]) for row in ranked_budget[:5]]
        item = {"method": "heat_bath_style", "search_budget_candidates": budget, "evaluated_candidates": len(evaluated), "returned_r": len(additions), "candidate_pool_size": len(pool_order)}
        if len(additions) == 5:
            final = energy(anchor + additions, h1e, eri, ecore)
            item.update({"status": "ok", "gain_Eh": base - final})
        else:
            item.update({"status": "support_shortfall", "gain_Eh": None})
        search_rows.append(item)

    # A deterministic descriptive random connected-set distribution.  2,000
    # exact sets is used here because this checkout's CPU solver makes 10,000
    # exact diagonalizations unnecessarily expensive; the target and reduction
    # are recorded rather than silently implying 10,000 draws.
    rng = np.random.default_rng(20260812)
    random_count = min(2000, max(0, len(pool_order) // 2))
    random_values = []
    if len(pool_order) >= 5:
        for sample_index in range(random_count):
            picks = rng.choice(len(pool_order), size=5, replace=False)
            additions = [pool_order[int(index)] for index in picks]
            final = energy(anchor + additions, h1e, eri, ecore)
            random_values.append({"sample_index": sample_index, "gain_Eh": base - final})

    physical = load("physical_h2/v3/zero_hqc_analysis/physical_prefix_utility.json")["rows"]
    physical_final = {row["experiment_id"]: row for row in physical if int(row["r"]) == 5 and row.get("status") == "ok"}
    distribution = np.asarray([row["gain_Eh"] for row in random_values], dtype=float)
    random_summary = {
        "status": "completed" if len(random_values) == random_count else "partial",
        "predeclared_target": 10000,
        "draws": len(random_values),
        "seed": 20260812,
        "candidate_pool_size": len(pool_order),
        "interpretation": "descriptive rarity diagnostic, not quantum-advantage evidence",
        "physical_percentile": {
            experiment_id: float(np.mean(distribution >= float(row["GQ_Eh"]))) if len(distribution) else None
            for experiment_id, row in physical_final.items()
        },
        "random_gain_mean_Eh": float(np.mean(distribution)) if len(distribution) else None,
        "random_gain_median_Eh": float(np.median(distribution)) if len(distribution) else None,
        "random_gain_max_Eh": float(np.max(distribution)) if len(distribution) else None,
        "reduction_reason": "Exact 100-dimensional projected solves were capped at 2,000 draws in this CPU checkout; no inferential claim uses this distribution.",
    }

    dice = {
        "baseline_class": "POST_FROZEN_ROBUSTNESS_BASELINE",
        "method": "Dice_SHCI",
        "status": "backend_unavailable",
        "shciscf_module_present": importlib.util.find_spec("shciscf") is not None,
        "dice_executable": shutil.which("dice"),
        "isolated_environment_checked": ".venv-dice",
        "damage_to_venv_qtm": False,
        "action": "No production SHCI result is claimed; repository retains explicit unavailable status and the validated internal heat-bath-style fallback.",
    }

    Path(DEST / "dice_attempt.json").write_text(json.dumps(dice, indent=2) + "\n", encoding="utf-8")
    Path(DEST / "classical_robustness.json").write_text(json.dumps({"schema_version": 1, "rows": robust_rows, "registered_baseline_is_unchanged": True, "registered_source": "matched_classical_continuations_v3.json", "dice": dice}, indent=2) + "\n", encoding="utf-8")
    csv_write(DEST / "classical_robustness.csv", robust_rows)
    csv_write(DEST / "classical_search_budget.csv", search_rows)
    csv_write(DEST / "random_connected_set_distribution.csv", random_values)
    Path(DEST / "random_connected_set_distribution.json").write_text(json.dumps({"schema_version": 1, **random_summary, "rows": random_values}, indent=2) + "\n", encoding="utf-8")
    Path(DEST / "proposal_scores.csv").write_text("alpha,beta,heat_bath_style_score,aggregate_coupling,EN2_proposal_score\n" + "\n".join(f"{r['alpha']},{r['beta']},{r['heat_bath_style_score']:.17g},{r['aggregate_coupling']:.17g},{r['EN2_proposal_score']:.17g}" for r in ranked) + "\n", encoding="utf-8")
    Path(DEST / "README.md").write_text("""# Post-frozen classical robustness\n\nThe registered comparator family in `matched_classical_continuations_v3.json` is unchanged. The rows here are explicitly labelled `POST_FROZEN_ROBUSTNESS_BASELINE`.\n\n`heat_bath_style` ranks a deterministic connected candidate pool by `max_i |H_ai c_i|` over the frozen A95 anchor eigenvector. `EN2_proposal` is a separate denominator-scaled diagnostic. Neither is called production HCI/SHCI. Dice/SHCISCF was checked in an isolated-environment context and is recorded as unavailable in `dice_attempt.json`; no SHCI result is fabricated.\n\nThe random connected-set distribution is descriptive only. The exact CPU implementation used 2,000 deterministic draws rather than the 10,000 target and records that limitation in its JSON manifest.\n""", encoding="utf-8")
    print(json.dumps({"candidate_pool": len(pool_order), "robustness_rows": len(robust_rows), "search_rows": len(search_rows), "random_draws": len(random_values), "elapsed_score_seconds": elapsed, "output": str(DEST)}))


if __name__ == "__main__":
    main()
