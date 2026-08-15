"""Generate compact B5 table artifacts and a source manifest."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/qat_phase_b5_2fe2s/tables"


def write_csv(name: str, rows: list[dict]) -> str:
    path = OUT / name
    keys = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader(); writer.writerows(rows)
    return str(path.relative_to(ROOT))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    support = json.loads((ROOT / "results/qat_phase_b5_2fe2s/correlations/support_gap_metrics.json").read_text())
    optimized_validation = json.loads((ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_validation.json").read_text())
    optimized_overlap = json.loads((ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_local_overlap.json").read_text())
    recovery = json.loads((ROOT / "results/qat_phase_b5_2fe2s/recovery/frozen_recovery_audit.json").read_text())
    canonical_recovery_50000_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_50000.json"
    canonical_recovery_50000 = json.loads(canonical_recovery_50000_path.read_text()) if canonical_recovery_50000_path.exists() else None
    structured_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json"
    structured = json.loads(structured_path.read_text()) if structured_path.exists() else None
    axis_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_axis_screen.json"
    axis = json.loads(axis_path.read_text()) if axis_path.exists() else None
    recovery_followup_paths = [
        ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_combined_j16_en_core118_batch100.json",
        ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_same_spin_j16_en_core164_batch100.json",
    ]
    recovery_followups = [json.loads(path.read_text()) for path in recovery_followup_paths if path.exists()]
    dice_corrected_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/dice_guided_training_path_high_angle_v2_recovery_5000.json"
    dice_corrected_recovery = json.loads(dice_corrected_recovery_path.read_text()) if dice_corrected_recovery_path.exists() else None
    design = json.loads((ROOT / "results/qat_phase_b5_2fe2s/sampler_design/correlated_sampler_design_grid.json").read_text())
    guided_graph = json.loads((ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json").read_text())
    guided_screen_paths = [
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J16_1k.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_S0p5_1k.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_S2_1k.json",
        ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_cov_1k.json",
    ]
    guided_screens = [json.loads(path.read_text()) for path in guided_screen_paths]
    guided_performance = []
    for artifact in guided_screens:
        row = artifact["results"][0]
        k100 = row["fixed_budget_variational"].get("100", {})
        guided_performance.append({
            "candidate": row["candidate"]["candidate_id"],
            "status": "K100 support-shortfall" if "energy_Eh" not in k100 else f"K100 {k100['energy_Eh']}; K500 support-shortfall",
            "energy_Eh": "not reached" if "energy_Eh" not in k100 else k100["energy_Eh"],
            "unique_valid": row["unique_valid_determinants"],
            "guided_support_weight": row["guided_support_weight_fraction"],
        })
    table_rows = []
    table_rows.append({"table": 1, "name": "reference-state sources and energies", "artifact": write_csv("table_01_reference_sources.csv", [
        {"source": "Dice SHCI", "status": "energy-only", "energy_Eh": -116.5277641139, "determinants": 1573366},
        {"source": "partial block2 DMRG", "status": "diagnostic non-converged", "energy_Eh": -116.60306191814968, "determinants": "not applicable"},
        {"source": "public Davidson metadata", "status": "vector not local", "energy_Eh": -116.60560912042631, "determinants": 240374016},
        {"source": "public guided Davidson 512 support", "status": "projected support reference", "energy_Eh": optimized_validation["energy_clean_room_slater_condon_eh"], "determinants": 512},
        {"source": "Tracker HCI", "status": "live reference", "energy_Eh": -116.605425, "determinants": "Tracker record"},
    ]), "status": "generated"})
    table_rows.append({"table": 2, "name": "target rank and coefficient distribution", "artifact": write_csv("table_02_target_rank_mass.csv", [{"rank": rank, "count": support["rank_counts"][str(rank)], "mass_fraction": support["rank_coefficient_mass_fraction"][str(rank)]} for rank in range(1, 5)]), "status": "generated"})
    table_rows.append({"table": 3, "name": "correlation graph statistics", "artifact": write_csv("table_03_correlation_graph.csv", [{"edge_set": key, "edge_count": len(json.loads((ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json").read_text())["occupation"]["edge_sets"][key]), "graph_source": "partial DMRG covariance"} for key in ("8", "16", "24", "32", "48", "64")] + [{"edge_set": f"guided_{family}_{requested}", "edge_count": int(requested), "graph_source": "held-out guided-support covariance", "design_mass_fraction": guided_graph["design_coefficient_mass_fraction"], "validation_mass_fraction": guided_graph["validation_coefficient_mass_fraction"]} for family in ("cross_spin", "same_spin", "combined") for requested in ("8", "16", "24", "32", "48", "64")]), "status": "generated_diagnostic"})
    table_rows.append({"table": 4, "name": "sampler architecture and resource estimates", "artifact": write_csv("table_04_sampler_resources.csv", [{"candidate": row["spec"]["candidate_id"], "family": row["family"], "layers": row["correlated_layers"], "jastrow_edges": row["actual_jastrow_edges_per_layer"], "logical_two_qubit_interactions": row["resource_metrics"]["logical_two_qubit_interactions"]} for row in design["rows"]]), "status": "generated_design_only"})
    table_rows.append({"table": 5, "name": "local sampler performance", "artifact": write_csv("table_05_local_sampler_performance.csv", [{"candidate": "B5 correlated grid", "status": "runtime-limited", "energy_Eh": "not measured"}, {"candidate": "B5 canonical LUCJ J8/L2 scale 4", "status": "completed zero-HQC screen; support-short at K=100/500; 99 unique valid; 40 mixed-spin shots", "energy_Eh": "not reached"}, {"candidate": "B5 canonical LUCJ J8/L2 scale 4, 2,000 shots", "status": "completed zero-HQC screen; support-short at K=500; 149 unique valid; 78 mixed-spin shots", "energy_Eh": "not reached"}, {"candidate": "B5 canonical LUCJ J8/L2 scale 6", "status": "K100 -116.23650546002649; K500 support-short", "energy_Eh": -116.23650546002649}, {"candidate": "B5 canonical LUCJ J8/L2 scale 8", "status": "K100 -116.23756816083203; K500 support-short", "energy_Eh": -116.23756816083203}, {"candidate": "B5 canonical LUCJ J16/L2 scale 4", "status": "K100 -116.22464571008484; K500 support-short", "energy_Eh": -116.22464571008484}, {"candidate": "B5 combined-spin J16/L2 scale 4", "status": "K100 -116.22127130537257; K500 support-short; 118 unique valid; 43 target hits; 57 mixed-spin shots", "energy_Eh": -116.22127130537257}, {"candidate": "B5 same-spin J16/L2 scale 4", "status": "K100 -116.22662653815055; K500 support-short; 164 unique valid; 39 target hits; 131 mixed-spin shots", "energy_Eh": -116.22662653815055}, {"candidate": "B4 best hardware-realistic sampler", "status": "frozen", "energy_Eh": -116.31921386990427}] + guided_performance), "status": "generated_with_gap"})
    recovery_rows = [{"proposal": row["proposal"], "K": row["K"], "energy_Eh": row["recovery"]["terminal_energy_Eh"], "status": row["status"]} for row in recovery["rows"]]
    if structured is not None:
        recovery_rows.extend({"proposal": f"canonical_lucj_structured/{run['method']}", "K": run["target_size"], "energy_Eh": run["terminal_energy_Eh"], "status": run["status"]} for run in structured["runs"])
    if axis is not None:
        recovery_rows.extend({"proposal": f"recovery_axis/{run['method']}/core{run['coefficient_core']}/batch{run['batch_size']}", "K": run["target_size"], "energy_Eh": run["terminal_energy_Eh"], "status": run["status"]} for run in axis["variants"])
    for artifact in recovery_followups:
        run = artifact["runs"][0]
        label = "combined_j16" if "combined" in artifact["sample_source"] else "same_spin_j16"
        recovery_rows.append({"proposal": f"canonical_lucj_structured/{label}/EN_TOP_B/core{run['coefficient_core']}/batch{run['batch_size']}", "K": run["target_size"], "energy_Eh": run["terminal_energy_Eh"], "status": run["status"]})
    if canonical_recovery_50000 is not None:
        recovery_rows.append({"proposal": "canonical_g8_d32_measured/EN_TOP_B/core1000", "K": canonical_recovery_50000["target_size"], "energy_Eh": canonical_recovery_50000["final_energy_Eh"], "status": canonical_recovery_50000["status"]})
    if dice_corrected_recovery is not None:
        recovery_rows.append({"proposal": "corrected_dice_training_path/EN_TOP_B", "K": dice_corrected_recovery["target_size"], "energy_Eh": dice_corrected_recovery["final_energy_Eh"], "status": dice_corrected_recovery["status"]})
    table_rows.append({"table": 6, "name": "Ext-SQD recovery", "artifact": write_csv("table_06_recovery.csv", recovery_rows), "status": "generated"})
    table_rows.append({"table": 7, "name": "matched classical controls", "artifact": write_csv("table_07_classical_controls.csv", [{"proposal": row["proposal"], "K": row["K"], "mean_energy_Eh": row["recovery"]["terminal_energy_Eh"]} for row in recovery["rows"] if row["proposal"] != "quantum_frequency"]), "status": "generated"})
    table_rows.append({"table": 8, "name": "emulator results", "artifact": write_csv("table_08_emulator.csv", [{"jobs": 0, "new_hqc": 0, "status": "not_authorized"}]), "status": "generated_gate_status"})
    table_rows.append({"table": 9, "name": "physical results", "artifact": write_csv("table_09_physical.csv", [{"stream": row["label"], "shots": row["shots"], "valid_shots": row["valid_shots"], "target_hits": row["target_hits_unique"], "target_mass_fraction": row["target_coefficient_mass_fraction_within_proxy"]} for row in support["historical_streams"]]), "status": "generated_frozen"})
    comparison_rows = [{"method": "HI-VQE", "energy_Eh": -116.6046821}, {"method": "HCI", "energy_Eh": -116.605425}, {"method": "public Davidson metadata", "energy_Eh": -116.60560912042631}, {"method": "public guided Davidson 512 support", "energy_Eh": optimized_validation["energy_clean_room_slater_condon_eh"]}, {"method": "best H2 seeded", "energy_Eh": -116.3585710099624}, {"method": "best B5 frozen recovery", "energy_Eh": -116.33847454387602}]
    if canonical_recovery_50000 is not None:
        comparison_rows.append({"method": "canonical measured EN K=50000", "energy_Eh": canonical_recovery_50000["final_energy_Eh"]})
    if dice_corrected_recovery is not None:
        comparison_rows.append({"method": "corrected Dice path EN K=5000", "energy_Eh": dice_corrected_recovery["final_energy_Eh"]})
    if structured is not None:
        comparison_rows.extend({"method": f"canonical LUCJ structured/{run['method']} K={run['target_size']}", "energy_Eh": run["terminal_energy_Eh"]} for run in structured["runs"] if run["target_size"] == 500)
    if axis is not None:
        comparison_rows.append({"method": "best recovery-axis EN core99 batch100 K=500", "energy_Eh": axis["best_variant"]["terminal_energy_Eh"]})
    for artifact in recovery_followups:
        run = artifact["runs"][0]
        label = "combined-spin J16" if "combined" in artifact["sample_source"] else "same-spin J16"
        comparison_rows.append({"method": f"canonical LUCJ {label} EN core{run['coefficient_core']} batch{run['batch_size']} K=500", "energy_Eh": run["terminal_energy_Eh"]})
    table_rows.append({"table": 10, "name": "final QAT comparison", "artifact": write_csv("table_10_final_comparison.csv", comparison_rows), "status": "generated_no_crossing"})
    table_rows.append({"table": 11, "name": "resource ledger", "artifact": write_csv("table_11_resource_ledger.csv", [{"phase": "B5 local", "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0}, {"phase": "historical H2", "provider_calls": "frozen ledger", "emulator_hqc": 0, "physical_hqc": "see physical_h2/hqc_ledger.json"}]), "status": "generated"})
    table_rows.append({"table": 12, "name": "claim ledger", "artifact": write_csv("table_12_claim_ledger.csv", [{"claim": "correlated BUDGET-SQD implementation", "status": "implemented/tested"}, {"claim": "QAT target crossed", "status": "not established"}, {"claim": "quantum advantage", "status": "not warranted"}, {"claim": "submission ready", "status": "no"}]), "status": "generated"})
    payload = {"schema_version": 1, "status": "B5_TABLE_SET_GENERATED", "table_count": len(table_rows), "tables": table_rows, "new_hqc": 0, "provider_calls": 0}
    (OUT / "table_manifest.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "table_count": len(table_rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
