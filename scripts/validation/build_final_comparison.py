"""Build strict raw-emulator versus matched-classical continuation tables."""
from __future__ import annotations
import csv, json, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

OUT = Path("results/budget_sqd_2fe2s")


def main() -> int:
    npz = np.load("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"); h1e, eri, ecore, nelec = npz["h1e"], npz["eri"], float(npz["ecore"]), (15, 15)
    proposal = json.loads((OUT / "proposal_supports.json").read_text(encoding="utf-8")); asci = next(row for row in proposal["records"] if row["method"] == "asci")["determinants"]; anchor = [Determinant(int(row["alpha"]), int(row["beta"])) for row in asci[:99]]; anchor_set = set(anchor)
    base = solve_exact_joint_subspace(anchor, h1e, eri, ecore, nelec).variational_energy
    classical = json.loads((OUT / "strong_classical_augmentation.json").read_text(encoding="utf-8"))["rows"]
    rows = []
    jobs = json.loads((OUT / "helios_1e_jobs.json").read_text(encoding="utf-8"))["completed_jobs"]
    for job in jobs:
        samples = np.asarray(np.load(job["raw_path"])["samples"], dtype=bool); dets = [Determinant.from_bool_array(row) for row in samples]; valid = [det for det in dets if det.is_valid(*nelec)]; counts = Counter(valid); ranked = [det for det, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0].alpha, item[0].beta)) if det not in anchor_set]
        for r in (1, 2, 5, 10):
            if len(ranked) < r: continue
            final = solve_exact_joint_subspace(anchor + ranked[:r], h1e, eri, ecore, nelec); gain = base - final.variational_energy
            rows.append({"source_type": "helios_1e_raw", "job_label": job["label"], "candidate_id": job["candidate_id"], "K": 100, "r": r, "quantum_status": "ok", "particle_valid_rate": job["particle_valid_rate"], "novel_valid": len(ranked), "gain_Eh": gain, "gain_per_shot_Eh": gain / max(job["shots"], 1), "solver_residual": final.residual_norm, "final_set_hash": hash_determinant_set(anchor + ranked[:r]), "job_ref": job["job_ref"], "raw_sha256": job["raw_sha256"]})
    for row in classical:
        # Classical continuation validity is independent of whether the
        # quantum side had enough support for the same r.
        if row["family"] != "common_asci_anchor" or row["K"] != 100 or row["classical_status"] != "ok": continue
        rows.append({"source_type": "classical_continuation", "job_label": "common_asci_anchor", "candidate_id": row["method"], "K": row["K"], "r": row["r"], "quantum_status": "not_applicable", "particle_valid_rate": None, "novel_valid": row["classical_returned_r"], "gain_Eh": row["classical_gain_Eh"], "gain_per_shot_Eh": None, "solver_residual": row["classical_solver_residual"], "final_set_hash": row["classical_final_set_hash"], "job_ref": None, "raw_sha256": None})
    fields = sorted({key for row in rows for key in row})
    with (OUT / "final_comparison_table.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    summary = ["# Final comparison table", "", "Raw Helios-1E jobs and matched common-ASCI classical continuations are listed separately. Quantum rows use strict no-fallback ranked valid support; classical rows use the same ASCI anchor and ordered continuation definition.", "", "No pooled result is promoted over the individual smoke, discovery, validation, and replication rows."]
    (OUT / "final_comparison_table.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "helios_rows": sum(row["source_type"] == "helios_1e_raw" for row in rows), "classical_rows": sum(row["source_type"] == "classical_continuation" for row in rows)})); return 0


if __name__ == "__main__": raise SystemExit(main())
