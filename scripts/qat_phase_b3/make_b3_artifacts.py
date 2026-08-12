#!/usr/bin/env python3
"""Create B3 tables, figures, and compact machine-readable summaries."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results" / "qat_phase_b3_2fe2s"
TABLES = BASE / "tables"
FIGURES = BASE / "figures"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)


def main() -> int:
    dynamic = json.loads((BASE / "production_dynamic/dynamic_benchmark.json").read_text())
    persistence = json.loads((BASE / "static_persistence/static_tail_persistence.json").read_text())
    emulator = json.loads((BASE / "emulator_existing/existing_emulator_reanalysis.json").read_text())
    rows = dynamic["results"]
    endpoint = [{"label": r["label"], "method": r["method"], "K": r["final_space_size"], "energy_Eh": r["final_energy_Eh"], "error_vs_HCI_mHa": r["error_vs_tracker_hci_mHa"], "wall_time_s": r["wall_time_s_including_final_solve"], "iterations": len(r["records"]), "candidate_evaluations": sum(x["generated_candidates"] for x in r["records"]), "unique_external_candidates": sum(x["unique_external_candidates"] for x in r["records"])} for r in rows]
    write_csv(TABLES / "table_1_mature_backend_comparison.csv", [
        {"backend": "Dice/SHCI", "version": "f0f0850de73f2f02953ff6552315889d47255b6f", "status": "unavailable_build_failed", "best_Eh": "", "Ndet": "", "time_s": "", "memory": ""},
        {"backend": "internal_dynamic_HCI/EN/ASCI", "version": "B3 local", "status": "runs", "best_Eh": min(r["final_energy_Eh"] for r in rows), "Ndet": 500, "time_s": max(r["wall_time_s_including_final_solve"] for r in rows), "memory": "not captured per run"},
    ])
    write_csv(TABLES / "table_2_production_classical_convergence.csv", endpoint)
    write_csv(TABLES / "table_3_static_K_persistence.csv", [
        {"checkpoint": checkpoint, "job": job, "margin_mHa": margin}
        for checkpoint, summary in persistence["summary"].items()
        for job, margin in summary["margins_mHa"].items()
    ])
    write_csv(TABLES / "table_4_start_seeded_quantum_comparison.csv", [r for r in endpoint if r["method"] == "HCI_TOP_B"])
    write_csv(TABLES / "table_5_injected_seed_comparison.csv", [{"status": "not_run", "reason": "engineering resolution after dynamic K250/K500 gate; no unresolved injection question justified new execution"}])
    write_csv(TABLES / "table_6_classical_rediscovery.csv", [{"status": "not_run", "reason": "engineering resolution; dynamic backend remains Failed relative to HCI"}])
    write_csv(TABLES / "table_7_existing_emulator_reanalysis.csv", [{"reusable_completed_npz": emulator["reusable_completed_npz_count"], "new_emulator_jobs": emulator["new_emulator_job_count"], "physical_execute_count": emulator["physical_execute_count"]}])
    write_csv(TABLES / "table_8_optional_new_emulator_results.csv", [{"new_jobs": 0, "new_HQC": 0, "status": "not_run"}])
    write_csv(TABLES / "table_9_claim_ledger.csv", [
        {"claim": "static frozen-tail persistence", "status": "observed", "evidence": "3/5 jobs >2 mHa at K500, K750, K1000"},
        {"claim": "dynamic quantum-seed convergence effect", "status": "not_established", "evidence": "matched HCI K250 physical starts do not reach Gold/Silver and controls are backend-limited"},
        {"claim": "quantum advantage", "status": "not_claimed", "evidence": "no resource-complete advantage audit; no new physical execution"},
    ])
    write_csv(TABLES / "table_10_physical_readiness.csv", [{"status": "not_ready", "device": "none", "shots": "none", "predicted_HQC": 0, "execute_submitted": "NO", "reason": "classical backend gate Failed"}])

    FIGURES.mkdir(parents=True, exist_ok=True)
    checkpoints = sorted(int(k) for k in persistence["summary"])
    jobs = sorted(next(iter(persistence["summary"].values()))["margins_mHa"])
    fig, ax = plt.subplots(figsize=(7, 4))
    for job in jobs:
        ax.plot(checkpoints, [persistence["summary"][str(k)]["margins_mHa"][job] for k in checkpoints], marker="o", label=job)
    ax.axhline(0, color="black", linewidth=0.7); ax.set(xlabel="Selected-space checkpoint K", ylabel="Seeded minus pure ASCI energy (mHa)", title="Frozen-tail persistence diagnostic"); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(FIGURES / "static_tail_persistence.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    labels = [f'{r["label"]}\n{r["method"]}' for r in endpoint]
    errors = [r["error_vs_HCI_mHa"] for r in endpoint]
    ax.bar(range(len(labels)), errors); ax.axhline(100, color="red", linestyle="--", linewidth=0.8, label="Bronze limit"); ax.set(xticks=range(len(labels)), xticklabels=labels, ylabel="Error to Tracker HCI (mHa)", title="Bounded dynamic SCI endpoint errors"); ax.tick_params(axis="x", labelsize=6); ax.legend(); fig.tight_layout(); fig.savefig(FIGURES / "dynamic_endpoint_errors.png", dpi=150); plt.close(fig)
    (BASE / "resource_accounting.json").write_text(json.dumps({"classical_wall_time_s_recorded": sum(r["wall_time_s_including_final_solve"] for r in rows), "new_B3_physical_HQC": 0, "new_B3_emulator_HQC": 0, "new_B3_emulator_jobs": 0, "provider_calls": 0, "memory": "per-run RSS was not captured by the initial benchmark runner", "disk_artifacts": "see git diff and results/qat_phase_b3_2fe2s"}, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
