#!/usr/bin/env python3
"""Regenerate B3 figures/tables/resource ledgers from authoritative artifacts."""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "results/qat_phase_b3_2fe2s"
FIG = BASE / "figures"
TAB = BASE / "tables"


def load(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def csv_write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys: keys.append(key)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys, lineterminator="\n"); writer.writeheader(); writer.writerows(rows)


def savefig(name: str, title: str, xlabel: str, ylabel: str, draw) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5)); draw(ax); ax.set_title(title); ax.set_xlabel(xlabel); ax.set_ylabel(ylabel); fig.tight_layout(); fig.savefig(FIG / name, dpi=160); plt.close(fig)


def detkey(d: dict) -> str:
    return f"{d['alpha']}:{d['beta']}"


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True); TAB.mkdir(parents=True, exist_ok=True)
    persistence = load(BASE / "static_persistence/static_tail_persistence.json", {"summary": {}})
    dynamic = load(BASE / "production_dynamic/dynamic_benchmark.json", {"results": []})
    results = dynamic.get("results", [])
    scaling = load(BASE / "scaling/sparse_scaling_probe.json", {"rows": []})
    experiments = BASE / "experiments_strict" if (BASE / "experiments_strict").exists() else BASE / "experiments"
    injection_files = sorted((experiments / "injection").glob("anchorK*.json")) if (experiments / "injection").exists() else []
    injection = [load(p) for p in injection_files]
    rediscovery = load(experiments / "rediscovery/classical_EN_rediscovery.json", {})
    emulator = load(experiments / "emulator_existing_dynamic/manifest_and_results.json", None)
    if emulator is None:
        emulator = load(BASE / "experiments/emulator_existing_dynamic/manifest_and_results.json", {"rows": []})
    emulator_inventory = load(BASE / "emulator_existing/EXISTING_EMULATOR_MANIFEST.json", {"rows": []})
    controls = load(experiments / "controls/random_seed_level_controls.json", {"rows": []})
    oracle = load(experiments / "controls/physical_support_oracle.json", {})

    # 1: static K=250->500 persistence, with K=750/1000 as extensions.
    def static_plot(ax):
        jobs = sorted(next(iter(persistence.get("summary", {"500": {"margins_mHa": {}}}).values()), {"margins_mHa": {}}).get("margins_mHa", {}))
        checkpoints = sorted(map(int, persistence.get("summary", {})))
        b2_k250 = {}
        b2_path = ROOT / "results/qat_b2_2fe2s/tables/table_trajectory_summary.csv"
        if not b2_path.exists(): b2_path = ROOT / "results/qat_phase_b2_2fe2s/tables/table_trajectory_summary.csv"
        if b2_path.exists():
            with b2_path.open(newline="") as handle:
                b2_rows = list(csv.DictReader(handle))
            pure = next((float(row["energy_Eh"]) for row in b2_rows if row.get("method") == "asci" and row.get("checkpoint") == "250"), None)
            if pure is not None:
                for job in jobs:
                    row = next((row for row in b2_rows if row.get("replicate") == job and row.get("checkpoint") == "250"), None)
                    if row is not None: b2_k250[job] = (pure - float(row["energy_Eh"])) * 1000.0
        for job in jobs:
            xs = [250] + checkpoints
            ys = [b2_k250.get(job, float("nan"))] + [persistence["summary"][str(k)]["margins_mHa"][job] for k in checkpoints]
            ax.plot(xs, ys, marker="o", label=job)
        ax.axhline(0, color="black", lw=.8); ax.legend(fontsize=7)
    savefig("01_static_K250_K500_persistence.png", "Static frozen-tail persistence (K=500, 750, 1000; K=250 baseline in B2)", "K", "seeded minus pure ASCI (mHa)", static_plot)

    # 2/3: iteration convergence and methods.
    def convergence(ax):
        for r in results:
            energies = [x["energy_Eh"] for x in r.get("records", [])]
            ks = [x["determinant_count"] for x in r.get("records", [])]
            if energies: ax.plot(ks, energies, marker=".", label=f'{r["label"]}/{r["method"]}')
        ax.legend(fontsize=6, ncol=2)
    savefig("02_production_classical_convergence.png", "Production dynamic-SCI convergence", "selected determinants", "variational energy (Eh)", convergence)
    def methods(ax):
        for r in results:
            if r["label"] == "pure_hf":
                e = [x["energy_Eh"] for x in r.get("records", [])]; k = [x["determinant_count"] for x in r.get("records", [])]
                if e: ax.plot(k, e, marker="o", label=r["method"])
        ax.legend()
    savefig("03_dynamic_HCI_EN_ASCI_convergence.png", "Dynamic score-method convergence from HF", "selected determinants", "variational energy (Eh)", methods)

    # 4: seed trajectories/endpoints.
    def seed_plot(ax):
        for r in results:
            if r["method"] == "HCI_TOP_B":
                e = [x["energy_Eh"] for x in r.get("records", [])]; k = [x["determinant_count"] for x in r.get("records", [])]
                if e: ax.plot(k, e, marker=".", label=r["label"])
        ax.legend(fontsize=7, ncol=2)
    savefig("04_quantum_vs_classical_seed_convergence.png", "Matched start-seeded dynamic comparison", "selected determinants", "variational energy (Eh)", seed_plot)

    # 5: injection, with an explicit no-data annotation if run was not feasible.
    def injection_plot(ax):
        grouped = {}
        for r in injection:
            label = r.get("label", "")
            if label: grouped.setdefault(label.split("_")[0], []).append((label, r["final_energy_Eh"]))
        if grouped:
            for anchor, vals in grouped.items(): ax.scatter([anchor] * len(vals), [v for _, v in vals], label=anchor)
        else: ax.text(.5, .5, "No injection results recorded", ha="center", va="center", transform=ax.transAxes)
    savefig("05_late_injection_comparisons.png", "Late-injection comparisons", "anchor checkpoint", "final energy (Eh)", injection_plot)

    # 6/7: resource metrics to target.
    def candidate_plot(ax):
        for r in results:
            cumulative = 0; xs=[]; ys=[]
            for x in r.get("records", []): cumulative += x["generated_candidates"]; xs.append(x["determinant_count"]); ys.append(cumulative)
            if xs: ax.plot(xs, ys, marker=".", label=f'{r["label"]}/{r["method"]}')
        ax.legend(fontsize=6, ncol=2)
    savefig("06_candidate_evaluations_to_target.png", "Cumulative generated connected candidates", "selected determinants", "raw candidate generations", candidate_plot)
    def det_plot(ax):
        for r in results:
            xs = [x["iteration"] for x in r.get("records", [])]; ys = [x["determinant_count"] for x in r.get("records", [])]
            if xs: ax.plot(xs, ys, marker=".", label=f'{r["label"]}/{r["method"]}')
        ax.legend(fontsize=6, ncol=2)
    savefig("07_determinant_counts_to_target.png", "Selected determinant counts by iteration", "SCI iteration", "selected determinants", det_plot)

    # 8/9: rediscovery and coefficient/effort.
    red_rows = rediscovery.get("rows", [])
    def red_plot(ax):
        for row in red_rows:
            x = row.get("first_generated_candidate_count")
            if x is not None: ax.scatter(x, row.get("measurement_rank", 0), label=row.get("job"))
        if red_rows: ax.legend(fontsize=7)
        else: ax.text(.5,.5,"No rediscovery trace recorded",ha="center",va="center",transform=ax.transAxes)
    savefig("08_classical_rediscovery_rank.png", "Classical rediscovery effort for physical determinants", "candidate evaluations before discovery", "measurement rank", red_plot)
    def coeff_plot(ax):
        for row in red_rows:
            if row.get("final_coefficient_abs") is not None and row.get("first_generated_candidate_count") is not None: ax.scatter(row["first_generated_candidate_count"], row["final_coefficient_abs"], label=row.get("job"))
        ax.axhline(1e-3, color="red", ls="--", label="importance threshold")
        if red_rows: ax.legend(fontsize=7)
        else: ax.text(.5,.5,"No rediscovery trace recorded",ha="center",va="center",transform=ax.transAxes)
    savefig("09_coefficient_vs_rediscovery_effort.png", "Final coefficient versus rediscovery effort", "candidate evaluations before discovery", "absolute final coefficient", coeff_plot)

    # 10: survival endpoint.
    def survival(ax):
        labels = [r["label"] for r in results if r["method"] == "HCI_TOP_B"]; errors = [r["error_vs_tracker_hci_mHa"] for r in results if r["method"] == "HCI_TOP_B"]
        if labels: ax.bar(range(len(labels)), errors); ax.set_xticks(range(len(labels)), labels, rotation=60, ha="right"); ax.axhline(100, color="red", ls="--")
    savefig("10_quantum_seed_survival.png", "Quantum-seed survival at frozen dynamic endpoint", "seed", "error to HCI (mHa)", survival)

    # 11: emulator vs physical utility.
    def transfer(ax):
        vals = [("physical", r["error_vs_tracker_hci_mHa"]) for r in results if r["method"] == "HCI_TOP_B"] + [("emulator", r["error_vs_HCI_mHa"]) for r in emulator.get("rows", [])]
        if vals:
            groups = {}
            for g,v in vals: groups.setdefault(g, []).append(v)
            ax.boxplot(list(groups.values()), tick_labels=list(groups)); ax.axhline(100, color="red", ls="--")
        else: ax.text(.5,.5,"No dynamic emulator reanalysis recorded",ha="center",va="center",transform=ax.transAxes)
    savefig("11_existing_emulator_vs_physical_utility.png", "Existing emulator versus physical production utility", "stratum", "error to HCI (mHa)", transfer)

    # 12: measurement/oracle support.
    def support(ax):
        if oracle.get("top5"):
            labels = ["measurement union", "HF oracle"]
            ax.bar(labels, [oracle.get("observed_support_size", 0), len(oracle["top5"])])
        else: ax.text(.5,.5,"Oracle diagnostic unavailable",ha="center",va="center",transform=ax.transAxes)
    savefig("12_oracle_vs_measurement_support.png", "Observed support versus HF-coupling oracle diagnostic", "support diagnostic", "determinant count", support)

    # 13: resource tradeoff.
    def resources(ax):
        rows = scaling.get("rows", [])
        if rows: ax.plot([r.get("actual_K", r.get("requested_K")) for r in rows], [r["total_wall_time_s"] for r in rows], marker="o", label="sparse build + solve"); ax.set_xscale("log"); ax.set_yscale("log")
        else: ax.text(.5,.5,"Scaling probe not recorded",ha="center",va="center",transform=ax.transAxes)
    savefig("13_resource_tradeoff_summary.png", "Sparse selected-space resource tradeoff", "selected-space size K (log)", "wall time seconds (log)", resources)

    # Authoritative tables.
    endpoint_rows = []
    for r in results:
        endpoint_rows.append({"label": r["label"], "method": r["method"], "K": r["final_space_size"], "energy_Eh": r["final_energy_Eh"], "error_vs_HCI_mHa": r["error_vs_tracker_hci_mHa"], "iterations": len(r["records"]), "raw_connected_candidates": sum(x["raw_connected_candidates"] for x in r["records"]), "coupling_evaluations": sum(x.get("coupling_evaluations", 0) for x in r["records"]), "unique_external_candidates": sum(x["unique_external_candidates"] for x in r["records"]), "wall_time_s": r["wall_time_s_including_final_solve"], "peak_rss_bytes": r.get("peak_rss_bytes", "not_recorded")})
    best = min(results, key=lambda r: r["final_energy_Eh"]) if results else {}
    csv_write(TAB / "table_1_mature_backend_comparison.csv", [
        {"backend": "Dice/SHCI", "version": "f0f0850de73f2f02953ff6552315889d47255b6f", "status": "unavailable_build_failed", "best_Eh": "N/A", "Ndet": "N/A", "time_s": "N/A", "memory": "N/A"},
        {"backend": "internal_dynamic_HCI/EN/ASCI", "version": "B3 strict local", "status": "B3_PRODUCTION_BACKEND_FAILED", "best_Eh": best.get("final_energy_Eh", "N/A"), "Ndet": best.get("final_space_size", "N/A"), "time_s": best.get("wall_time_s_including_final_solve", "N/A"), "memory": max((r.get("peak_rss_bytes", 0) for r in results), default="N/A")},
    ])
    csv_write(TAB / "table_2_production_classical_convergence.csv", endpoint_rows)
    csv_write(TAB / "table_3_static_K_persistence.csv", [{"checkpoint": k, "job": j, "margin_mHa": v} for k,s in persistence.get("summary", {}).items() for j,v in s.get("margins_mHa", {}).items()])
    csv_write(TAB / "table_4_start_seeded_quantum_comparison.csv", [r for r in endpoint_rows if r["method"] == "HCI_TOP_B"])
    csv_write(TAB / "table_5_injected_seed_comparison.csv", [{"label": r.get("label"), "K": r.get("final_space_size"), "energy_Eh": r.get("final_energy_Eh"), "error_vs_HCI_mHa": r.get("error_vs_tracker_hci_mHa"), "status": "completed"} for r in injection] or [{"status": "not_run"}])
    csv_write(TAB / "table_6_classical_rediscovery.csv", red_rows or [{"status": "not_run"}])
    dynamic_by_label = {}
    for path in (experiments / "emulator_existing_dynamic").glob("emu_*.json") if (experiments / "emulator_existing_dynamic").exists() else []:
        item = load(path, {})
        if item.get("label"): dynamic_by_label[item["label"]] = item
    if not dynamic_by_label:
        for path in (BASE / "experiments/emulator_existing_dynamic").glob("emu_*.json"):
            item = load(path, {})
            if item.get("label"): dynamic_by_label[item["label"]] = item
    inventory_rows = []
    for row in emulator_inventory.get("rows", []):
        label = "emu_" + __import__("hashlib").sha256(str(ROOT / row["sample_path"]).encode()).hexdigest()[:16]
        dyn = dynamic_by_label.get(label, {})
        inventory_rows.append({**row, "dynamic_status": "reanalysis_completed" if dyn else "inventory_only_resource_cap", "dynamic_label": label if dyn else None, "dynamic_final_energy_Eh": dyn.get("final_energy_Eh"), "dynamic_error_vs_HCI_mHa": dyn.get("error_vs_tracker_hci_mHa", dyn.get("error_vs_HCI_mHa"))})
    csv_write(TAB / "table_7_existing_emulator_reanalysis.csv", inventory_rows or emulator.get("rows", []) or [{"status": "inventory_only"}])
    csv_write(TAB / "table_8_optional_new_emulator_results.csv", [{"new_jobs": 0, "new_HQC": 0, "status": "not_run", "decision": "NO_NEW_EMULATOR_NEEDED"}])
    csv_write(TAB / "table_9_claim_ledger.csv", [
        {"claim": "static frozen-tail persistence", "status": "observed", "evidence": "3/5 jobs >2 mHa at K500, K750, K1000"},
        {"claim": "dynamic production backend", "status": "failed", "evidence": "best recorded endpoint remains >100 mHa from Tracker HCI"},
        {"claim": "quantum seed", "status": "early_effect_only", "evidence": "static support signal; no production convergence advantage established"},
        {"claim": "determinant discovery advantage", "status": "unresolved", "evidence": "rediscovery trace is diagnostic, not a claim"},
        {"claim": "quantum advantage", "status": "not_claimed", "evidence": "complete advantage audit not satisfied"},
        {"claim": "new physical execution", "status": "forbidden_and_zero", "evidence": "physical_execute_count=0"},
    ])
    csv_write(TAB / "table_10_physical_readiness.csv", [{"classification": "NO_FURTHER_2FE2S_QPU_RECOMMENDED", "device": "N/A", "shots": "N/A", "predicted_HQC": "N/A", "exact_HUGR_hash": "N/A", "execute_submitted": "NO"}])
    # Resource ledger covers all categories and explicitly labels N/A values.
    total_wall = sum(float(r.get("wall_time_s_including_final_solve", 0)) for r in results) + sum(float(r.get("wall_time_s", 0)) for r in injection)
    total_cpu = sum(float(r.get("cpu_user_s", 0)) + float(r.get("cpu_system_s", 0)) for r in results)
    emulator_wall = sum(float(r.get("wall_time_s", 0)) for r in emulator.get("rows", []))
    emulator_cpu = sum(float(r.get("cpu_user_s", 0)) + float(r.get("cpu_system_s", 0)) for r in emulator.get("rows", []))
    disk = sum(p.stat().st_size for p in BASE.rglob("*") if p.is_file())
    (BASE / "resource_accounting.json").write_text(json.dumps({"schema_version": 2, "classical_wall_time_s_recorded": total_wall, "classical_cpu_hours_recorded": "not_captured_by_original_benchmark_runner", "classical_cpu_hours_single_core_upper_bound": total_wall / 3600.0, "peak_memory_bytes_recorded": max([r.get("peak_rss_bytes", 0) for r in results] + [0]), "disk_bytes_b3_artifacts": disk, "historical_physical_h2_HQC": "preserved_source_ledgers_only; not B3 spend", "historical_emulator_HQC": 259.1 + 217.72, "historical_emulator_reanalysis_wall_time_s": emulator_wall, "historical_emulator_reanalysis_cpu_hours": emulator_cpu / 3600.0, "new_B3_emulator_HQC": 0, "new_B3_emulator_jobs": 0, "emulator_seconds": emulator_wall, "syntax_checks": "historical/source manifests preserved; no B3 provider syntax call", "provider_calls": 0, "notes": "All B3 dynamic results use local frozen input artifacts; physical and emulator strata are not pooled. CPU time for the original nine-run benchmark was not captured and is labeled rather than inferred."}, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
