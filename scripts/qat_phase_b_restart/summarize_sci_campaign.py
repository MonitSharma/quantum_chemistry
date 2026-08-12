"""Create B-R tables, figures, leave-one-job-out diagnostics, and report inputs."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results" / "qat_phase_b_restart_2fe2s"
H2 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
TARGET_EH = -116.605425
HCI_EH = -116.605425


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: object):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_rows(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_table(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["status"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def group(rows):
    final = [r for r in rows if int(r["cycle"]) == 2]
    result = {}
    for row in final:
        result.setdefault(row["method"], []).append(row)
    return result


def main() -> int:
    rows = read_rows(OUT / "trajectories" / "sci_trajectories.csv")
    by_method = group(rows)
    final_rows = []
    for method, values in by_method.items():
        energies = np.array([float(v["energy_Eh"]) for v in values])
        final_rows.append({"method": method, "replicates": len(values), "best_energy_Eh": float(energies.min()), "mean_energy_Eh": float(energies.mean()), "std_energy_mHa": float(energies.std(ddof=1) * 1000) if len(values) > 1 else 0.0, "best_error_to_HCI_mHa": float((energies.min() - HCI_EH) * 1000), "mean_error_to_HCI_mHa": float((energies.mean() - HCI_EH) * 1000), "mean_cartesian_dimension": float(np.mean([int(v["cartesian_dimension"]) for v in values])), "mean_wall_time_s": float(np.mean([float(v["wall_time_s"]) for v in values])), "target_crossed": bool(np.any(energies <= TARGET_EH))})
    final_rows.sort(key=lambda x: x["best_energy_Eh"])
    write_table(OUT / "reports" / "table_final_sci_comparison.csv", final_rows)
    (OUT / "reports" / "table_final_sci_comparison.md").write_text("# Final SCI comparison\n\n| Method | Replicates | Best E (Eh) | Mean E (Eh) | Best error to live HCI (mHa) | Mean dimension | Target crossed |\n|---|---:|---:|---:|---:|---:|---|\n" + "\n".join(f"| {x['method']} | {x['replicates']} | {x['best_energy_Eh']:.9f} | {x['mean_energy_Eh']:.9f} | {x['best_error_to_HCI_mHa']:.3f} | {x['mean_cartesian_dimension']:.0f} | {'yes' if x['target_crossed'] else 'no'} |" for x in final_rows) + "\n", encoding="utf-8")

    # Leave-one-job-out support diagnostic is deliberately measurement-only.
    jobs = ["H2_v2_25", "H2_v2_50", "H2_v3_confirm_01", "H2_v3_confirm_02", "H2_v3_confirm_03"]
    orderings = {}
    for label in jobs:
        with np.load(H2 / ("v2/discovery/primary_25/samples.npz" if label == "H2_v2_25" else "v2/discovery/primary_50/samples.npz" if label == "H2_v2_50" else f"v3/jobs/h2_v3_r5_confirm_{label[-2:]}/samples.npz"), allow_pickle=False) as data:
            arr = np.asarray(data[data.files[0]], dtype=np.uint8)
        from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
        orderings[label], _ = rank_quantum_samples(arr, nelec=(15, 15))
    union = set(orderings[jobs[0]])
    loo = []
    for omitted in jobs:
        support = set(d for label in jobs if label != omitted for d in orderings[label])
        all_support = set(d for label in jobs for d in orderings[label])
        loo.append({"omitted_job": omitted, "remaining_unique_valid_support": len(support), "full_unique_valid_support": len(all_support), "support_retained_fraction": len(support & all_support) / len(all_support) if all_support else 0.0})
    write_json(OUT / "ablations" / "leave_one_job_out_support.json", {"schema_version": 1, "jobs": jobs, "rows": loo, "interpretation": "measurement-only support robustness; no SCI rerun or Hamiltonian reranking"})

    # Derived target and discovery rows.
    discovery = [{"method": x["method"], "replicate": x["replicate"], "cycle": x["cycle"], "energy_Eh": float(x["energy_Eh"]), "error_to_live_HCI_mHa": (float(x["energy_Eh"]) - HCI_EH) * 1000, "target_crossed": float(x["energy_Eh"]) <= TARGET_EH} for x in rows]
    write_table(OUT / "reports" / "table_discovery_trajectories.csv", discovery)
    write_json(OUT / "tracker_comparison" / "live_tracker_comparison.json", {"schema_version": 1, "live_tracker_hci_energy_Eh": HCI_EH, "live_tracker_source": "Tracker submissions.json issue-187 retrieved during B1", "target_crossing_definition": "SCI energy <= -116.605425 Eh", "target_crossed": False, "best_local_sci_energy_Eh": float(min(float(x["energy_Eh"]) for x in rows)), "best_local_error_to_live_HCI_mHa": float((min(float(x["energy_Eh"]) for x in rows) - HCI_EH) * 1000), "conclusion": "No target crossing under the frozen two-expansion local SCI schedule."})
    write_json(OUT / "tracker_comparison" / "electronic_structure_comparison.json", {"schema_version": 1, "reference": "live Tracker HCI submission", "energy_Eh": HCI_EH, "comparison_basis": "same 20-orbital complete active space after B1 unitary-equivalence resolution", "local_sci_best_Eh": float(min(float(x["energy_Eh"]) for x in rows)), "quantum_seed_best_Eh": float(min(float(x["energy_Eh"]) for x in by_method.get("quantum_h2", []))), "classical_best_Eh": float(min(float(x["energy_Eh"]) for x in by_method.get("classical_asci", []))), "interpretation": "The local SCI restart does not reproduce the live HCI target; no quantum-seed advantage is established."})

    try:
        import matplotlib.pyplot as plt
        plt.rcParams.update({"figure.dpi": 130, "axes.grid": True, "grid.alpha": 0.25, "font.size": 9})
        figdir = OUT / "figures"
        figdir.mkdir(parents=True, exist_ok=True)
        # 1 architecture/provenance diagram
        fig, ax = plt.subplots(figsize=(8, 3)); ax.axis("off")
        boxes = [(0.03, "Tracker FCIDUMP"), (0.27, "B1 unitary\nequivalence"), (0.51, "Frozen H2\nsamples"), (0.75, "Matched SCI")]
        for x, label in boxes:
            ax.text(x, .5, label, ha="center", va="center", bbox={"boxstyle":"round,pad=.8", "fc":"#e8f1fb", "ec":"#2b5d8a"})
        for x in [0.15, 0.39, 0.63]: ax.annotate("", xy=(x + .07, .5), xytext=(x, .5), arrowprops={"arrowstyle":"->", "lw":1.5})
        fig.savefig(figdir / "01_restart_architecture.png", bbox_inches="tight"); plt.close(fig)
        # 2 trajectories
        fig, ax = plt.subplots(figsize=(8, 4))
        for method, values in by_method.items():
            for v in values: ax.plot([int(x["cycle"]) for x in rows if x["method"] == method and x["replicate"] == v["replicate"]], [float(x["energy_mHa"]) for x in rows if x["method"] == method and x["replicate"] == v["replicate"]], alpha=.25 if len(values)>1 else .8, label=method if len(values)==1 else None)
        ax.axhline(HCI_EH * 1000, color="black", ls="--", label="live Tracker HCI")
        ax.set(xlabel="SCI expansion cycle", ylabel="Energy (mHa)"); ax.legend(fontsize=7, ncol=2); fig.savefig(figdir / "02_energy_trajectories.png", bbox_inches="tight"); plt.close(fig)
        # 3 errors by method
        fig, ax = plt.subplots(figsize=(8, 4)); labels=[x["method"] for x in final_rows]; errs=[x["mean_error_to_HCI_mHa"] for x in final_rows]; ax.barh(labels, errs, color="#4c78a8"); ax.set(xlabel="Mean error to live HCI (mHa)"); fig.savefig(figdir / "03_error_to_tracker_hci.png", bbox_inches="tight"); plt.close(fig)
        # 4 dimension vs energy
        fig, ax = plt.subplots(figsize=(7, 4));
        for method, values in by_method.items(): ax.scatter([int(v["cartesian_dimension"]) for v in values], [(float(v["energy_Eh"])-HCI_EH)*1000 for v in values], label=method, alpha=.75)
        ax.set(xlabel="Final Cartesian dimension", ylabel="Error to live HCI (mHa)"); ax.legend(fontsize=7); fig.savefig(figdir / "04_dimension_vs_error.png", bbox_inches="tight"); plt.close(fig)
        # 5 runtime
        fig, ax = plt.subplots(figsize=(8, 4)); ax.bar([x["method"] for x in final_rows], [x["mean_wall_time_s"] for x in final_rows], color="#f58518"); ax.tick_params(axis="x", rotation=55); ax.set(ylabel="Mean final-cycle wall time (s)"); fig.savefig(figdir / "05_wall_time.png", bbox_inches="tight"); plt.close(fig)
        # 6 survival
        surv=read_json(OUT / "survival" / "seed_survival.json")["runs"]; fig, ax=plt.subplots(figsize=(8,4)); ax.bar([x["method"]+"/"+x["replicate"] for x in surv], [x["seed_survival_fraction"] for x in surv], color="#54a24b"); ax.set_ylim(0,1.05); ax.tick_params(axis="x", rotation=80); ax.set(ylabel="Seed determinants surviving (fraction)"); fig.savefig(figdir / "06_seed_survival.png", bbox_inches="tight"); plt.close(fig)
        # 7 random robustness histogram
        rnd=read_json(OUT / "ablations" / "random_seed_robustness.json")["rows"]; fig, ax=plt.subplots(figsize=(7,4)); ax.hist([x["cartesian_dimension"] for x in rnd], bins=20, color="#b279a2"); ax.set(xlabel="Random seed Cartesian dimension", ylabel="Count"); fig.savefig(figdir / "07_random_seed_robustness.png", bbox_inches="tight"); plt.close(fig)
        # 8 live target comparison
        best=min(float(x["energy_Eh"]) for x in rows); fig, ax=plt.subplots(figsize=(7,4)); ax.bar(["best local SCI", "live Tracker HCI"], [best, HCI_EH], color=["#e45756", "#4c78a8"]); ax.set(ylabel="Energy (Eh)"); fig.savefig(figdir / "08_live_tracker_comparison.png", bbox_inches="tight"); plt.close(fig)
    except Exception as exc:
        write_json(OUT / "figures" / "figure_generation_error.json", {"status": "FAIL", "error": repr(exc)})
        raise

    manifest = {"schema_version": 1, "status": "PASS", "figures": sorted(str(x.relative_to(ROOT)) for x in (OUT / "figures").glob("*.png")), "tables": ["results/qat_phase_b_restart_2fe2s/reports/table_final_sci_comparison.csv", "results/qat_phase_b_restart_2fe2s/reports/table_discovery_trajectories.csv"], "best_local_sci_energy_Eh": float(min(float(x["energy_Eh"]) for x in rows)), "target_crossed": False, "hardware_recommendation": "SCI_SIGNAL_TOO_WEAK_STOP_HARDWARE"}
    write_json(OUT / "reports" / "report_inputs.json", manifest)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
