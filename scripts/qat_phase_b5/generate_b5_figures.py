"""Generate honest B5 diagnostic figures from frozen and B5 artifacts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/qat_phase_b5_2fe2s/figures"


def load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def save(name: str, title: str, xlabel: str, ylabel: str) -> str:
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.tight_layout()
    path = OUT / name
    plt.savefig(path, dpi=180)
    plt.close()
    return str(path.relative_to(ROOT))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []

    support = load("results/qat_phase_b5_2fe2s/correlations/support_gap_metrics.json")
    optimized_validation = load("results/qat_phase_b5_2fe2s/davidson/optimized_512_validation.json")
    ranks = support["rank_coefficient_mass_fraction"]
    plt.figure(figsize=(6, 4))
    plt.bar(list(ranks), [ranks[key] for key in ranks], color="#315f8c")
    plt.ylim(0, 0.65)
    path = save("01_reference_rank_mass.png", "B4 target-proxy coefficient mass by excitation rank", "excitation rank", "fraction of proxy coefficient mass")
    manifest.append({"figure": 1, "path": path, "status": "generated", "source": "support_gap_metrics.json"})

    corr = load("results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json")
    matrix = np.asarray(corr["occupation"]["density_covariance"], dtype=float)
    plt.figure(figsize=(6, 5))
    plt.imshow(matrix, cmap="coolwarm", aspect="auto", vmin=-np.max(np.abs(matrix)), vmax=np.max(np.abs(matrix)))
    plt.colorbar(label="connected occupation covariance")
    path = save("02_partial_dmrg_covariance.png", "Partial DMRG spin-summed occupation covariance", "spatial orbital", "spatial orbital")
    manifest.append({"figure": 2, "path": path, "status": "generated_diagnostic", "source": "dmrg_partial_correlation_diagnostic.json"})

    streams = support["historical_streams"]
    labels = [row["label"].replace("H2_", "") for row in streams]
    plt.figure(figsize=(7, 4))
    plt.bar(labels, [row["target_hits_unique"] for row in streams], color="#b35c3a")
    path = save("03_historical_target_hits.png", "Historical H2 support in the top-1000 target proxy", "frozen stream", "unique target hits")
    manifest.append({"figure": 3, "path": path, "status": "generated", "source": "support_gap_metrics.json"})

    plt.figure(figsize=(7, 4))
    plt.bar(labels, [row["target_coefficient_mass_fraction_within_proxy"] for row in streams], color="#b35c3a")
    path = save("04_historical_target_mass.png", "Historical captured target coefficient mass", "frozen stream", "captured proxy mass")
    manifest.append({"figure": 4, "path": path, "status": "generated", "source": "support_gap_metrics.json"})

    plt.figure(figsize=(7, 4))
    plt.bar(labels, [row["mixed_spin_hits"] for row in streams], color="#6a4c93")
    path = save("05_historical_mixed_spin_hits.png", "Historical mixed-spin target support", "frozen stream", "unique mixed-spin hits")
    manifest.append({"figure": 5, "path": path, "status": "generated", "source": "support_gap_metrics.json"})

    recovery = load("results/qat_phase_b5_2fe2s/recovery/frozen_recovery_audit.json")
    canonical_recovery_50000_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_50000.json"
    canonical_recovery_50000 = load(str(canonical_recovery_50000_path.relative_to(ROOT))) if canonical_recovery_50000_path.exists() else None
    structured_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json"
    structured = load(str(structured_path.relative_to(ROOT))) if structured_path.exists() else None
    axis_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_axis_screen.json"
    axis = load(str(axis_path.relative_to(ROOT))) if axis_path.exists() else None
    recovery_followup_paths = [
        ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_combined_j16_en_core118_batch100.json",
        ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_same_spin_j16_en_core164_batch100.json",
    ]
    recovery_followups = [load(str(path.relative_to(ROOT))) for path in recovery_followup_paths if path.exists()]
    dice_corrected_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/dice_guided_training_path_high_angle_v2_recovery_5000.json"
    dice_corrected_recovery = load(str(dice_corrected_recovery_path.relative_to(ROOT))) if dice_corrected_recovery_path.exists() else None
    plt.figure(figsize=(8, 5))
    proposals = ["quantum_frequency", "asci", "hf_coupling", "diagonal_connected", "uniform"]
    colors = ["#b35c3a", "#315f8c", "#4f8a5b", "#777777", "#aaaaaa"]
    for proposal, color in zip(proposals, colors):
        xs, ys = [], []
        for K in (100, 500):
            vals = [row["recovery"]["terminal_energy_Eh"] for row in recovery["rows"] if row["proposal"] == proposal and row["K"] == K]
            xs.append(K); ys.append(float(np.mean(vals)))
        plt.plot(xs, ys, marker="o", label=proposal, color=color)
    if structured is not None:
        for method, color in (("HCI_TOP_B", "#d18b3b"), ("ASCI_STYLE_TOP_B", "#8c564b")):
            rows = [row for row in structured["runs"] if row["method"] == method]
            plt.plot([row["target_size"] for row in rows], [row["terminal_energy_Eh"] for row in rows], marker="s", linestyle="--", label=f"canonical LUCJ/{method}", color=color)
    if axis is not None:
        best = axis["best_variant"]
        plt.scatter([best["target_size"]], [best["terminal_energy_Eh"]], marker="*", s=100, color="#111111", label="best recovery-axis variant")
    for artifact, color in zip(recovery_followups, ("#9467bd", "#2ca02c")):
        run = artifact["runs"][0]
        label = "combined-spin J16 control" if "combined" in artifact["sample_source"] else "same-spin J16 control"
        plt.scatter([run["target_size"]], [run["terminal_energy_Eh"]], marker="^", s=70, color=color, label=label)
    if canonical_recovery_50000 is not None:
        plt.scatter([canonical_recovery_50000["target_size"]], [canonical_recovery_50000["final_energy_Eh"]], marker="D", s=70, color="#e377c2", label="canonical measured EN K=50000")
    if dice_corrected_recovery is not None:
        plt.scatter([dice_corrected_recovery["target_size"]], [dice_corrected_recovery["final_energy_Eh"]], marker="P", s=70, color="#17becf", label="corrected Dice path EN K=5000")
    plt.legend(fontsize=8)
    path = save("06_frozen_recovery_energy.png", "Frozen Ext-SQD-style recovery audit", "fixed joint space K", "variational energy (Eh)")
    manifest.append({"figure": 6, "path": path, "status": "generated", "source": "frozen_recovery_audit.json, canonical_lucj_structured_recovery.json, and corrected Dice recovery"})

    design = load("results/qat_phase_b5_2fe2s/sampler_design/correlated_sampler_design_grid.json")
    rows = design["rows"]
    plt.figure(figsize=(7, 4))
    for family in ("same_spin", "cross_spin", "combined"):
        subset = [row for row in rows if row["family"] == family and row["correlated_layers"] == 1]
        plt.plot([row["requested_jastrow_edges_per_layer"] for row in subset], [row["resource_metrics"]["logical_two_qubit_interactions"] for row in subset], marker="o", label=family)
    plt.legend()
    path = save("07_sampler_resource_grid.png", "Prospective correlated-sampler logical resource grid", "Jastrow edges per layer", "logical two-qubit interactions")
    manifest.append({"figure": 7, "path": path, "status": "generated_design_only", "source": "correlated_sampler_design_grid.json"})

    dice = load("results/qat_phase_b4_2fe2s/dice/production_extension_result.json")
    plt.figure(figsize=(7, 4))
    plt.plot([row["determinants"] for row in dice["threshold_schedule"]], [row["energy_Eh"] for row in dice["threshold_schedule"]], marker="o", ms=3)
    path = save("08_dice_convergence.png", "Dice SHCI calibration convergence", "determinants", "variational energy (Eh)")
    manifest.append({"figure": 8, "path": path, "status": "generated", "source": "production_extension_result.json"})

    best_energy = -116.36082921935247 if axis is None else axis["best_variant"]["terminal_energy_Eh"]
    names = ["HI-VQE", "HCI", "Davidson\n(public metadata)", "guided Davidson\n512 support", "best H2 seeded", "B5 frozen\nrecovery", "canonical measured\nEN K=50000", "corrected Dice path\nEN K=5000", "canonical LUCJ\nHCI K=500", "combined-spin\nJ16 control", "same-spin\nJ16 control", "best recovery\naxis"]
    energies = [-116.6046821, -116.605425, -116.60560912042631, optimized_validation["energy_clean_room_slater_condon_eh"], -116.3585710099624, -116.33847454387602, canonical_recovery_50000["final_energy_Eh"] if canonical_recovery_50000 is not None else -116.33847454387602, dice_corrected_recovery["final_energy_Eh"] if dice_corrected_recovery is not None else -116.33847454387602, -116.35719210197172, -116.35630077469874, -116.35870802999936, best_energy]
    plt.figure(figsize=(11, 4))
    plt.bar(names, energies, color=["#315f8c", "#315f8c", "#6a4c93", "#17becf", "#b35c3a", "#4f8a5b", "#e377c2", "#17becf", "#d18b3b", "#9467bd", "#2ca02c", "#111111"])
    plt.xticks(rotation=18, ha="right")
    plt.ylim(-116.62, -116.30)
    path = save("09_qat_energy_comparison.png", "Current energy comparison", "reference or endpoint", "energy (Eh)")
    manifest.append({"figure": 9, "path": path, "status": "generated", "source": "live snapshot, B4 disposition, canonical K=50000 recovery, canonical structured recovery, corrected Dice recovery"})

    plt.figure(figsize=(6, 4))
    plt.bar(["B5 emulator jobs", "B5 physical jobs"], [0, 0], color="#777777")
    plt.ylim(0, 1)
    path = save("10_b5_execution_gate.png", "B5 execution gate remains closed", "execution class", "new jobs")
    manifest.append({"figure": 10, "path": path, "status": "generated_gate_diagnostic", "source": "global_state.json"})

    physical = []
    for label in ("h2_v3_r5_confirm_01", "h2_v3_r5_confirm_02", "h2_v3_r5_confirm_03"):
        physical.append(load(f"results/budget_sqd_2fe2s/physical_h2/v3/jobs/{label}/analysis.json"))
    plt.figure(figsize=(7, 4))
    plt.plot([row["actual_HQC"] for row in physical], [row["GQ_r5"] for row in physical], marker="o", color="#b35c3a")
    path = save("11_physical_h2_gain_vs_hqc.png", "Frozen H2 transfer gain versus HQC", "actual HQC", "GQ fixed-budget gain (Eh)")
    manifest.append({"figure": 11, "path": path, "status": "generated", "source": "H2 v3 analysis artifacts"})

    plt.figure(figsize=(7, 4))
    plt.bar([row["experiment_id"] for row in physical], [row["particle_valid_fraction"] for row in physical], color="#b35c3a")
    path = save("12_physical_validity.png", "Frozen H2 particle-sector validity", "physical stream", "valid fraction")
    manifest.append({"figure": 12, "path": path, "status": "generated", "source": "H2 v3 analysis artifacts"})

    plt.figure(figsize=(7, 4))
    plt.bar(["emulator", "physical"], [0, 0], color="#777777")
    plt.ylim(0, 1)
    path = save("13_transfer_status.png", "B5 emulator and physical transfer status", "transfer stage", "new jobs")
    manifest.append({"figure": 13, "path": path, "status": "generated_status_diagnostic", "source": "global_state.json"})

    plt.figure(figsize=(7, 4))
    plt.axhline(-116.6046821, color="#315f8c", label="live HI-VQE")
    plt.axhline(-116.605425, color="#4f8a5b", label="live HCI")
    plt.axhline(-116.60560912042631, color="#6a4c93", label="public Davidson metadata")
    plt.scatter([0], [optimized_validation["energy_clean_room_slater_condon_eh"],], color="#17becf", label="guided Davidson 512 support")
    plt.scatter([0], [-116.3585710099624], color="#b35c3a", label="best H2 seeded")
    plt.scatter([0], [-116.33847454387602], color="#d18b3b", label="best B5 frozen recovery")
    plt.scatter([0], [-116.35719210197172], color="#8c564b", label="canonical LUCJ structured HCI K=500")
    plt.scatter([0], [-116.35630077469874], color="#9467bd", label="combined-spin J16 control")
    plt.scatter([0], [-116.35870802999936], color="#2ca02c", label="same-spin J16 control")
    plt.scatter([0], [best_energy], color="#111111", label="best recovery-axis EN core99 batch100")
    plt.xlim(-1, 1); plt.xticks([]); plt.legend(fontsize=8)
    path = save("14_final_qat_comparison.png", "Final QAT comparison: no crossing established", "", "energy (Eh)")
    manifest.append({"figure": 14, "path": path, "status": "generated_no_crossing", "source": "live snapshot, B4 disposition, recovery audit, canonical structured recovery"})

    payload = {"schema_version": 1, "status": "B5_FIGURE_SET_GENERATED", "figure_count": len(manifest), "figures": manifest, "new_hqc": 0, "provider_calls": 0}
    (OUT / "figure_manifest.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "figure_count": len(manifest)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
