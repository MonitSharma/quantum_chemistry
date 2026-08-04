"""Generate phase-two matched classical continuations and ASCI convergence evidence."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.augmentation_benchmark import select_novel
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_asci_proposals,
    generate_denominator_proxy_proposals,
    generate_diagonal_connected_proposals,
    generate_hf_singles_doubles,
    generate_uniform_proposals,
)
from chemistry.budget_sqd.system import CanonicalSystem

OUT = Path("results/budget_sqd_2fe2s")
KS = (100, 250, 500, 1000)
RS = (1, 2, 5, 10)
ASCI_ITERS = (1, 2, 4, 8, 16)


def _hash(dets: list[Determinant]) -> str:
    return hash_determinant_set(dets)


def _jaccard(left: list[Determinant], right: list[Determinant]) -> float:
    a, b = set(left), set(right)
    return len(a & b) / len(a | b) if a or b else 1.0


def _select(anchor: list[Determinant], ordered: list[Determinant], r: int, source: str) -> dict:
    selected = select_novel(anchor, ordered, r, proposal_source=source, mode="strict")
    return {"status": selected.status, "selected": list(selected.selected),
            "available_novel": selected.available_novel, "returned_r": selected.returned_r,
            "requested_r": r, "fallback_used": selected.fallback_used}


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _proposal_families(system: CanonicalSystem, max_k: int) -> tuple[dict[str, list[Determinant]], dict]:
    common = {"norb": system.norb, "nelec": system.nelec, "h1e": system.h1e,
              "eri": system.eri, "ecore": system.ecore, "k_max": max_k}
    makers = {
        "uniform": lambda: generate_uniform_proposals(norb=system.norb, nelec=system.nelec, k_max=max_k, seed=0),
        "hf_coupling": lambda: generate_hf_singles_doubles(ranking="abs_hf_coupling", **common),
        "mp2_proxy": lambda: generate_hf_singles_doubles(ranking="mp2_proxy", **common),
        "denominator_proxy": lambda: generate_denominator_proxy_proposals(**common),
        "diagonal_connected": lambda: generate_diagonal_connected_proposals(**common),
        "hf_singles_doubles_diagonal": lambda: generate_hf_singles_doubles(ranking="diagonal", **common),
        "asci": lambda: generate_asci_proposals(n_iterations=1, search_size=2500, **common),
    }
    proposals, metadata = {}, {}
    for name, maker in makers.items():
        started = time.perf_counter()
        result = maker()
        ordered = [item.determinant for item in result.items]
        proposals[name] = ordered
        metadata[name] = {
            "returned_k": len(ordered), "determinant_hash": _hash(ordered),
            "proposal_converged": result.converged,
            "wall_time_seconds": time.perf_counter() - started,
            "generator_wall_time_seconds": result.wall_time_seconds,
            "warnings": result.warnings, "parameters": result.parameters,
            "software_versions": result.software_versions,
        }
        print(name, len(ordered), flush=True)
    return proposals, metadata


def run_continuations(system: CanonicalSystem, *, common_hf_only: bool = False) -> tuple[list[dict], dict]:
    proposals, metadata = _proposal_families(system, max(KS))
    cache = {}
    previous_rows = {}
    previous_path = OUT / "strong_classical_augmentation.json"
    if previous_path.is_file():
        previous_payload = json.loads(previous_path.read_text(encoding="utf-8"))
        previous_rows = {(row.get("family"), row.get("method"), int(row.get("K")), int(row.get("r"))): row
                         for row in previous_payload.get("rows", [])}
    certified_curve = {}
    curve_path = OUT / "classical_ek_curves.csv"
    if curve_path.is_file():
        with curve_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row.get("status") == "ok":
                    certified_curve[(row["method"], int(row["K"]))] = {
                        "energy": float(row["energy_Eh"]),
                        "residual": float(row["residual_norm"]),
                        "hash": row.get("determinant_hash"),
                    }

    def solve(dets: list[Determinant]):
        key = _hash(dets)
        if key not in cache:
            cache[key] = solve_exact_joint_subspace(dets, system.h1e, system.eri, system.ecore, system.nelec)
        return cache[key]

    rows = []
    for family, anchor_method in (("common_asci_anchor", "asci"), ("common_hf_coupling_anchor", "hf_coupling")):
        if common_hf_only and family != "common_hf_coupling_anchor":
            continue
        for method, ordered in proposals.items():
            for k in KS:
                for r in RS:
                    anchor = proposals[anchor_method][:k-r]
                    selection = _select(anchor, ordered, r, method)
                    row = {"family": family, "anchor_method": anchor_method, "method": method,
                           "K": k, "r": r, "anchor_size": len(anchor),
                           "anchor_hash": _hash(anchor), "proposal_hash": metadata[method]["determinant_hash"],
                           "proposal_converged": metadata[method]["proposal_converged"],
                           "available_novel": selection["available_novel"],
                           "returned_r": selection["returned_r"], "fallback_used": False,
                           "status": selection["status"]}
                    prior = previous_rows.get((family, method, k, r))
                    prior_final_hash = prior.get("classical_final_set_hash") if prior else None
                    if (prior and prior.get("classical_status") == selection["status"]
                            and prior.get("anchor_hash") == row["anchor_hash"]
                            and prior_final_hash == _hash(anchor + selection["selected"])):
                        row.update({"status": "ok", "final_cardinality": prior.get("final_cardinality"),
                                    "anchor_energy_Eh": prior.get("anchor_energy_Eh"),
                                    "final_energy_Eh": prior.get("classical_energy_Eh"),
                                    "gain_Eh": prior.get("classical_gain_Eh"),
                                    "solver_residual": prior.get("classical_solver_residual"),
                                    "energy_source": "revalidated_existing_strict_artifact",
                                    "final_set_hash": prior_final_hash})
                        rows.append(row)
                        continue
                    if selection["status"] == "ok" and len(anchor) == k-r:
                        base = solve(anchor)
                        if method == anchor_method and (method, k) in certified_curve:
                            base_energy = base.variational_energy
                            final_energy = certified_curve[(method, k)]["energy"]
                            final_residual = certified_curve[(method, k)]["residual"]
                            energy_source = "certified_existing_curve"
                        else:
                            final = solve(anchor + selection["selected"])
                            base_energy = base.variational_energy
                            final_energy = final.variational_energy
                            final_residual = final.residual_norm
                            energy_source = "phase2_exact_joint"
                        row.update({"status": "ok", "final_cardinality": len(anchor) + r,
                                    "anchor_energy_Eh": base_energy,
                                    "final_energy_Eh": final_energy,
                                    "gain_Eh": base_energy - final_energy,
                                    "solver_residual": final_residual,
                                    "energy_source": energy_source,
                                    "final_set_hash": _hash(anchor + selection["selected"])})
                    else:
                        row.update({"status": "support_shortfall", "final_cardinality": None,
                                    "anchor_energy_Eh": None, "final_energy_Eh": None,
                                    "gain_Eh": None, "solver_residual": None, "final_set_hash": None})
                    rows.append(row)
    for method, ordered in proposals.items():
        if common_hf_only:
            break
        for k in KS:
            for r in RS:
                anchor = ordered[:k-r]
                selection = _select(anchor, ordered, r, method)
                row = {"family": "same_method_anchor", "anchor_method": method, "method": method,
                       "K": k, "r": r, "anchor_size": len(anchor), "anchor_hash": _hash(anchor),
                       "proposal_hash": metadata[method]["determinant_hash"],
                       "proposal_converged": metadata[method]["proposal_converged"],
                       "available_novel": selection["available_novel"], "returned_r": selection["returned_r"],
                       "fallback_used": False, "status": selection["status"]}
                prior = previous_rows.get(("same_method_anchor", method, k, r))
                prior_final_hash = prior.get("classical_final_set_hash") if prior else None
                if (prior and prior.get("classical_status") == selection["status"]
                        and prior.get("anchor_hash") == row["anchor_hash"]
                        and prior_final_hash == _hash(anchor + selection["selected"])):
                    row.update({"status": "ok", "final_cardinality": prior.get("final_cardinality"),
                                "anchor_energy_Eh": prior.get("anchor_energy_Eh"),
                                "final_energy_Eh": prior.get("classical_energy_Eh"),
                                "gain_Eh": prior.get("classical_gain_Eh"),
                                "solver_residual": prior.get("classical_solver_residual"),
                                "energy_source": "revalidated_existing_strict_artifact",
                                "final_set_hash": prior_final_hash})
                    rows.append(row)
                    continue
                if selection["status"] == "ok":
                    base = solve(anchor)
                    if (method, k) in certified_curve:
                        base_energy = base.variational_energy
                        final_energy = certified_curve[(method, k)]["energy"]
                        final_residual = certified_curve[(method, k)]["residual"]
                        energy_source = "certified_existing_curve"
                    else:
                        final = solve(anchor + selection["selected"])
                        base_energy = base.variational_energy
                        final_energy = final.variational_energy
                        final_residual = final.residual_norm
                        energy_source = "phase2_exact_joint"
                    row.update({"status": "ok", "final_cardinality": k,
                                "anchor_energy_Eh": base_energy,
                                "final_energy_Eh": final_energy,
                                "gain_Eh": base_energy - final_energy,
                                "solver_residual": final_residual,
                                "energy_source": energy_source,
                                "final_set_hash": _hash(anchor + selection["selected"])})
                else:
                    row.update({"final_cardinality": None, "anchor_energy_Eh": None,
                                "final_energy_Eh": None, "gain_Eh": None,
                                "solver_residual": None, "final_set_hash": None})
                rows.append(row)
    return rows, metadata


def run_asci_convergence(system: CanonicalSystem, search_size: int) -> list[dict]:
    common = {"norb": system.norb, "nelec": system.nelec, "h1e": system.h1e,
              "eri": system.eri, "ecore": system.ecore, "k_max": 100,
              "core_size": 1, "search_size": search_size}
    previous = None
    rows = []
    for iterations in ASCI_ITERS:
        started = time.perf_counter()
        proposal = generate_asci_proposals(n_iterations=iterations, **common)
        ordered = [item.determinant for item in proposal.items]
        energy = solve_exact_joint_subspace(ordered[:100], system.h1e, system.eri, system.ecore, system.nelec)
        jaccard = _jaccard(previous[:100], ordered[:100]) if previous is not None else None
        previous_energy = rows[-1]["energy_Eh"] if rows else None
        delta = abs(energy.variational_energy - previous_energy) if previous_energy is not None else None
        converged = previous is not None and delta < 1e-6 and jaccard >= 0.99
        rows.append({"iterations": iterations, "energy_Eh": energy.variational_energy,
                     "returned_support": len(ordered), "determinant_hash": _hash(ordered),
                     "top_K": 100, "top_K_jaccard_previous": jaccard,
                     "energy_change_Eh": delta, "solver_residual": energy.residual_norm,
                     "proposal_converged": proposal.converged, "convergence_criterion_met": converged,
                     "label": "converged_asci" if converged else "fixed_iteration_asci_diagnostic",
                     "runtime_seconds": time.perf_counter() - started})
        previous = ordered
        print("asci_iterations", iterations, len(ordered), flush=True)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--system", default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    parser.add_argument("--common-hf-only", action="store_true", help="only compute the new common HF-coupling family")
    parser.add_argument("--asci-only", action="store_true", help="only run the ASCI convergence study")
    parser.add_argument("--skip-asci", action="store_true")
    parser.add_argument("--asci-search-size", type=int, default=1000)
    args = parser.parse_args()
    system = CanonicalSystem.load(args.system)
    if args.asci_only:
        asci_rows = run_asci_convergence(system, args.asci_search_size)
        asci_payload = {"schema_version": 2, "iterations": ASCI_ITERS,
                        "search_size": args.asci_search_size,
                        "criterion": "abs energy change < 1e-6 Eh and top-K Jaccard >= 0.99",
                        "rows": asci_rows, "submitted_jobs": 0}
        (OUT / "asci_convergence_study.json").write_text(json.dumps(asci_payload, indent=2, default=str) + "\n", encoding="utf-8")
        _write_csv(OUT / "asci_convergence_study.csv", asci_rows)
        label = asci_rows[-1]["label"] if asci_rows else "fixed_iteration_asci_diagnostic"
        (OUT / "asci_convergence_study.md").write_text(f"# ASCI convergence study\n\nSearch size: {args.asci_search_size}. Final label: `{label}`.\n", encoding="utf-8")
        print(json.dumps({"asci_rows": len(asci_rows), "asci_label": label}))
        return 0
    rows, metadata = run_continuations(system, common_hf_only=args.common_hf_only)
    if args.common_hf_only:
        prior_path = OUT / "matched_classical_continuations_v2.json"
        if not prior_path.is_file():
            prior_path = OUT / "strong_classical_augmentation.json"
        if prior_path.is_file():
            prior = json.loads(prior_path.read_text(encoding="utf-8"))
            rows = [row for row in prior.get("rows", []) if row.get("family") != "common_hf_coupling_anchor"] + rows
    payload = {"schema_version": 2, "grid_K": KS, "grid_r": RS,
               "anchor_families": ["common_asci_anchor", "common_hf_coupling_anchor", "same_method_anchor"],
               "methods": metadata, "rows": rows,
               "selection_rule": "complete ordered proposal scan, stable deduplication against anchor, no fallback or padding",
               "submitted_jobs": 0}
    (OUT / "matched_classical_continuations_v2.json").write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    _write_csv(OUT / "matched_classical_continuations_v2.csv", rows)
    ok = [row for row in rows if row["status"] == "ok"]
    (OUT / "matched_classical_continuations_v2.md").write_text(
        "# Matched classical continuations v2\n\n"
        f"Strict rows: {len(rows)}; complete rows: {len(ok)}; shortfalls: {len(rows)-len(ok)}.\n\n"
        "Each classical method scans its complete ordered proposal list after removing anchor duplicates. Quantum support is not consulted.\n",
        encoding="utf-8")
    if args.skip_asci:
        print(json.dumps({"continuation_rows": len(rows), "complete_rows": len(ok), "asci_rows": 0, "asci_label": "not_run_by_request"}))
        return 0
    asci_rows = run_asci_convergence(system, args.asci_search_size)
    asci_payload = {"schema_version": 2, "iterations": ASCI_ITERS, "search_size": args.asci_search_size,
                    "criterion": "abs energy change < 1e-6 Eh and top-K Jaccard >= 0.99",
                    "rows": asci_rows, "submitted_jobs": 0}
    (OUT / "asci_convergence_study.json").write_text(json.dumps(asci_payload, indent=2, default=str) + "\n", encoding="utf-8")
    _write_csv(OUT / "asci_convergence_study.csv", asci_rows)
    label = asci_rows[-1]["label"] if asci_rows else "fixed_iteration_asci_diagnostic"
    (OUT / "asci_convergence_study.md").write_text(
        f"# ASCI convergence study\n\nFinal label: `{label}`. The frozen criterion is absolute energy change < 1e-6 Eh and top-K Jaccard >= 0.99.\n",
        encoding="utf-8")
    print(json.dumps({"continuation_rows": len(rows), "complete_rows": len(ok), "asci_rows": len(asci_rows), "asci_label": label}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
