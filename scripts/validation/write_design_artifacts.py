"""Materialize design-source, angle, iteration, and final decision artifacts."""
from __future__ import annotations
import json
from pathlib import Path

OUT = Path("results/budget_sqd_2fe2s")


def main() -> int:
    generation = json.loads((OUT / "circuit_generations.json").read_text(encoding="utf-8")); screening = json.loads((OUT / "local_screening_results.json").read_text(encoding="utf-8")); growth = json.loads((OUT / "local_support_growth.json").read_text(encoding="utf-8"))
    sources = generation["source_data"]
    graph_payload = {"schema_version": 1, "mutual_information_available": False, "converged_ccsd_available": False, "orbital_character_labels_available": False, "sources": sources, "source_policy": "Only ASCI rank-weighted transitions, exact HF single matrix elements, normalized one/two-electron aggregates, and an explicitly labelled MO-locality proxy were used.", "candidate_source_mapping": [{"candidate_id": row["candidate_id"], "generation": row["candidate_id"].split("_")[0] + "_" + row["candidate_id"].split("_")[1], "spatial_edges": row["spatial_graph_edges"], "graph_weight_count": len(row["graph_weights"]), "source_hash": row["source_hash"]} for row in generation["candidates"]]}
    (OUT / "chemistry_graph_sources.json").write_text(json.dumps(graph_payload, indent=2) + "\n", encoding="utf-8")
    gate_by_id = {row["candidate_id"]: row for row in screening["promotion_gates"]}
    angle_rows = []
    for row in generation["candidates"]:
        if row["candidate_id"].startswith("generation_2"):
            gate = gate_by_id[row["candidate_id"]]
            dev = [item for item in growth["growth_rows"] if item["candidate_id"] == row["candidate_id"] and item["mode"] == "development" and item["shots"] == 250]
            angle_rows.append({"candidate_id": row["candidate_id"], "scale_and_transform": row["candidate_id"].replace("generation_2_hybrid_angle_", "schedule_"), "development_unique_at_250_max": max((item["unique_valid"] for item in dev), default=0), "development_gain_max_Eh": max((item["gain_for_supported_r10_or_less_Eh"] or 0.0 for item in dev), default=0.0), "validation_was_not_used_for_selection": True, "promotion_gate_passed": gate["passed"]})
    (OUT / "angle_optimization_results.json").write_text(json.dumps({"schema_version": 1, "objective": "support and strict no-fallback gain screening", "development_seeds": growth["development_seeds"], "validation_seeds": growth["validation_seeds"], "rows": angle_rows, "selection_policy": "Choose only from development metrics; validation is held out."}, indent=2) + "\n", encoding="utf-8")
    log = ["# Circuit iteration log", "", "## Generation 0 — frozen scaffold", "", "The original generic sinusoidal pool was retained as historical evidence. Its first support audit exposed a local simulator state-update bug; those pre-fix support conclusions are not used as scientific evidence.", "", "## Generation 1 — source-informed graphs", "", "ASCI rank-weighted transitions, exact HF single couplings, and normalized Hamiltonian weights were used to build four MST families. The HF-coupling MST passed the complete local promotion gate; the other families failed mainly on the 250-shot unique-support threshold.", "", "## Generation 2 — controlled angle schedules", "", "The hybrid graph was held fixed while bounded angle scale/transform schedules changed. The strongest schedule passed the complete local promotion gate. Selection used development seeds only.", "", "## Generation 3 — sparse hybrid plus three edges", "", "Adding three strongest hybrid edges did not pass the full gate. It was not promoted.", "", "## Emulator result", "", "Two promoted candidates were costed. Helios-1E completed smoke/discovery for both; generation_1_hf_mst completed 100-shot validation and an independent 100-shot replication. The generation_2 100-shot validation failed with provider parser error code 1000 at zero charge, so it was not retried blindly.", "", "Decision: retain the replicated candidate as promising but do not claim general quantum advantage or physical-hardware superiority."]
    (OUT / "ITERATION_LOG.md").write_text("\n".join(log) + "\n", encoding="utf-8")
    decision = "PROMISING_BUT_REQUIRES_MORE_EMULATOR_VALIDATION"
    decision_text = f"# NEXT_DECISION\n\n## {decision}\n\nThe replicated `generation_1_hf_mst` candidate produced positive strict no-fallback gains in both 100-shot Helios-1E jobs and exceeded the strongest certified common-ASCI continuation at supported r=5 in the validation and replication rows. However, emulator particle validity was 90–91%, the second promoted candidate failed its 100-shot provider run, and the evidence is still one replicated candidate. No physical Helios execution is authorized by this result.\n"
    (OUT / "NEXT_DECISION.md").write_text(decision_text, encoding="utf-8")
    return 0


if __name__ == "__main__": raise SystemExit(main())
