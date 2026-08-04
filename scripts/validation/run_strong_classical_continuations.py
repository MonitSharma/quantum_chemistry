"""Run matched classical continuation and strict quantum augmentation families.

This is a local-only experiment.  Every continuation is taken from the next
novel determinants of an ordered proposal list; no independent K-sized draw is
relabelled as a continuation.  Quantum shortfalls are retained as explicit
rows and are never padded.
"""
from __future__ import annotations

import argparse, csv, hashlib, json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.augmentation_benchmark import select_novel
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_asci_proposals, generate_denominator_proxy_proposals,
    generate_diagonal_connected_proposals, generate_hf_singles_doubles,
    generate_uniform_proposals,
)
from chemistry.budget_sqd.system import CanonicalSystem

OUT = Path("results/budget_sqd_2fe2s")
GRID_K = (100, 250, 500, 1000)
GRID_R = (1, 2, 5, 10)


def _sample_determinants(path: Path) -> list[Determinant]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    result: list[Determinant] = []
    for record in payload["records"]:
        for row in record["sample_stream"]["samples"]:
            determinant = Determinant.from_sqd_convention(np.asarray(row, dtype=bool))
            if determinant.is_valid(15, 15) and determinant not in result:
                result.append(determinant)
    return result


def _proposal_hash(items: list[Determinant]) -> str:
    return hash_determinant_set(items)


def _select_from_ordered(anchor: list[Determinant], ordered: list[Determinant], r: int, source: str) -> dict:
    selection = select_novel(anchor, ordered, r, proposal_source=source, mode="strict")
    return {"status": selection.status, "selected": list(selection.selected),
            "available_novel": selection.available_novel, "requested_r": r,
            "returned_r": selection.returned_r, "fallback_used": False}


def _main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--system", default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    parser.add_argument("--max-k", type=int, default=1000)
    args = parser.parse_args()
    system = CanonicalSystem.load(args.system)
    common = dict(norb=system.norb, nelec=system.nelec, h1e=system.h1e, eri=system.eri, ecore=system.ecore)
    k_max = max(args.max_k, max(GRID_K))

    makers = {
        "uniform": lambda: generate_uniform_proposals(k_max=k_max, seed=2026, **{k: common[k] for k in ("norb", "nelec")}),
        "hf_coupling": lambda: generate_hf_singles_doubles(k_max=k_max, ranking="abs_hf_coupling", **common),
        "mp2_proxy": lambda: generate_hf_singles_doubles(k_max=k_max, ranking="mp2_proxy", **common),
        "denominator_proxy": lambda: generate_denominator_proxy_proposals(k_max=k_max, **common),
        "diagonal_connected": lambda: generate_diagonal_connected_proposals(k_max=k_max, **common),
        "hf_singles_doubles_diagonal": lambda: generate_hf_singles_doubles(k_max=k_max, ranking="diagonal", **common),
        "asci": lambda: generate_asci_proposals(k_max=k_max, n_iterations=1, search_size=2500, **common),
    }
    proposals = {}
    metadata = {}
    for name, maker in makers.items():
        started = time.perf_counter()
        proposal = maker()
        ordered = [item.determinant for item in proposal.items]
        proposals[name] = ordered
        metadata[name] = {"requested_k": k_max, "returned_k": len(ordered),
                          "determinant_hash": _proposal_hash(ordered),
                          "proposal_converged": proposal.converged,
                          "wall_time_seconds": time.perf_counter() - started,
                          "generator_wall_time_seconds": proposal.wall_time_seconds,
                          "warnings": proposal.warnings,
                          "parameters": proposal.parameters,
                          "software_versions": proposal.software_versions}
        print(name, len(ordered), flush=True)

    quantum = _sample_determinants(OUT / "cudaq_local_sampling.json")
    solver_cache: dict[str, object] = {}

    def solve(dets: list[Determinant]):
        key = _proposal_hash(dets)
        if key not in solver_cache:
            solver_cache[key] = solve_exact_joint_subspace(dets, system.h1e, system.eri, system.ecore, system.nelec)
        return solver_cache[key]

    rows = []
    for family in ("same_method_anchor", "common_asci_anchor"):
        for method, ordered in proposals.items():
            for K in GRID_K:
                for r in GRID_R:
                    anchor_method = method if family == "same_method_anchor" else "asci"
                    anchor_ordered = proposals[anchor_method]
                    anchor = anchor_ordered[: K - r]
                    # Scan the complete ordered proposal list.  A K-r slice can
                    # contain anchor duplicates and falsely report a shortfall.
                    classical_selection = _select_from_ordered(anchor, ordered, r, f"{method}_continuation")
                    quantum_selection = _select_from_ordered(anchor, quantum, r, "cudaq_local_pooled_raw_valid")
                    row = {"family": family, "method": method, "anchor_method": anchor_method,
                           "K": K, "r": r, "anchor_size": len(anchor),
                           "anchor_hash": _proposal_hash(anchor),
                           "quantum_source": "cudaq_local_pooled_raw_valid",
                           "classical_source": method,
                           "quantum_available_novel": quantum_selection["available_novel"],
                           "classical_available_novel": classical_selection["available_novel"],
                           "quantum_returned_r": quantum_selection["returned_r"],
                           "classical_returned_r": classical_selection["returned_r"],
                           "quantum_fallback_used": False, "classical_fallback_used": False,
                           "quantum_status": quantum_selection["status"],
                           "classical_status": classical_selection["status"],
                           "proposal_hash": metadata[method]["determinant_hash"]}
                    if quantum_selection["status"] == "ok" and classical_selection["status"] == "ok":
                        base = solve(anchor)
                        q = solve(anchor + quantum_selection["selected"])
                        c = solve(anchor + classical_selection["selected"])
                        row.update({"status": "ok", "anchor_energy_Eh": base.variational_energy,
                                    "quantum_energy_Eh": q.variational_energy,
                                    "classical_energy_Eh": c.variational_energy,
                                    "quantum_gain_Eh": base.variational_energy - q.variational_energy,
                                    "classical_gain_Eh": base.variational_energy - c.variational_energy,
                                    "delta_gain_Eh": c.variational_energy - q.variational_energy,
                                    "quantum_final_set_hash": _proposal_hash(anchor + quantum_selection["selected"]),
                                    "classical_final_set_hash": _proposal_hash(anchor + classical_selection["selected"]),
                                    "quantum_solver_residual": q.residual_norm,
                                    "classical_solver_residual": c.residual_norm,
                                    "final_cardinality": K})
                    else:
                        row.update({"status": "support_shortfall", "quantum_gain_Eh": None,
                                    "classical_gain_Eh": None, "delta_gain_Eh": None,
                                    "quantum_final_set_hash": None, "classical_final_set_hash": None,
                                    "quantum_solver_residual": None, "classical_solver_residual": None,
                                    "final_cardinality": None})
                    rows.append(row)

    OUT.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "grid_K": GRID_K, "grid_r": GRID_R,
               "quantum_support_hash": _proposal_hash(quantum), "quantum_support_size": len(quantum),
               "proposal_metadata": metadata, "rows": rows, "submitted_jobs": 0,
               "fallback_policy": "strict primary; no padding; diagnostic rows are separate"}
    (OUT / "strong_classical_augmentation.json").write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    continuation_payload = {"schema_version": 1, "grid_K": GRID_K, "grid_r": GRID_R,
                            "methods": metadata, "continuation_definition": "next ordered novel determinants after anchor",
                            "submitted_jobs": 0}
    (OUT / "strong_classical_continuations.json").write_text(json.dumps(continuation_payload, indent=2, default=str) + "\n", encoding="utf-8")
    fieldnames = sorted({key for row in rows for key in row})
    with (OUT / "strong_classical_continuations.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames); writer.writeheader(); writer.writerows(rows)
    ok = [row for row in rows if row["status"] == "ok"]
    short = [row for row in rows if row["status"] == "support_shortfall"]
    summary = ["# Strong matched classical continuations", "",
               f"Rows: {len(rows)}; complete strict comparisons: {len(ok)}; quantum support shortfalls: {len(short)}.",
               "", "The primary comparison uses ordered same-method and common-ASCI anchors. No fallback or padding is used; shortfalls are not assigned zero gain.",
               "", "Quantum support is pooled from the existing local CUDA-Q streams and is local evidence only."]
    (OUT / "strong_classical_augmentation.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "complete": len(ok), "support_shortfall": len(short), "quantum_support": len(quantum)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
