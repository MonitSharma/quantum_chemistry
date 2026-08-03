"""Analyze raw Helios-1E smoke/discovery results without pooled-only claims."""
from __future__ import annotations
import json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

OUT = Path("results/budget_sqd_2fe2s")


def main() -> int:
    jobs = json.loads((OUT / "helios_1e_jobs.json").read_text(encoding="utf-8"))
    support = json.loads((OUT / "proposal_supports.json").read_text(encoding="utf-8"))
    asci = next(row for row in support["records"] if row["method"] == "asci")["determinants"]
    anchor = [Determinant(int(row["alpha"]), int(row["beta"])) for row in asci[:99]]
    asci_continuation = {Determinant(int(row["alpha"]), int(row["beta"])) for row in asci[99:100]}
    npz = np.load("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    rows = []
    for job in jobs.get("completed_jobs", []):
        samples = np.asarray(np.load(job["raw_path"])["samples"], dtype=bool)
        dets = [Determinant.from_bool_array(row) for row in samples]
        valid = [det for det in dets if det.is_valid(15, 15)]
        unique = sorted(set(valid), key=lambda det: (det.alpha, det.beta))
        novel_anchor = [det for det in unique if det not in set(anchor)]
        novel_asci = [det for det in unique if det not in asci_continuation]
        counts = Counter(valid); total = max(len(valid), 1); entropy = -sum((count / total) * math.log2(count / total) for count in counts.values())
        record = {"label": job["label"], "candidate_id": job["candidate_id"], "shots": job["shots"],
                  "job_ref": job["job_ref"], "particle_valid_rate": job["particle_valid_rate"],
                  "unique_valid": len(unique), "duplicate_rate": 1.0 - len(unique) / max(len(valid), 1),
                  "empirical_entropy_bits": entropy, "novel_to_asci_anchor": len(novel_anchor),
                  "novel_to_asci_continuation": len(novel_asci), "valid_support_hash": hash_determinant_set(unique),
                  "raw_sha256": job["raw_sha256"], "valid_determinants": [{"alpha": det.alpha, "beta": det.beta} for det in unique]}
        if unique:
            base = solve_exact_joint_subspace(anchor, npz["h1e"], npz["eri"], float(npz["ecore"]), (15, 15))
            # Only supported r values are evaluated; no padding is introduced.
            additions = novel_anchor[:min(10, len(novel_anchor))]
            final = solve_exact_joint_subspace(anchor + additions, npz["h1e"], npz["eri"], float(npz["ecore"]), (15, 15))
            record.update({"supported_r": len(additions), "strict_no_fallback_gain_Eh": base.variational_energy - final.variational_energy,
                           "solver_residual": final.residual_norm})
        else:
            record.update({"supported_r": 0, "strict_no_fallback_gain_Eh": None, "solver_residual": None})
        rows.append(record)
    by_candidate = {}
    for row in rows:
        if row["label"] == "discovery": by_candidate[row["candidate_id"]] = row
    score_rows = []
    for candidate_id, row in sorted(by_candidate.items()):
        score = 0.5 * (row["unique_valid"] / 25.0) + 0.3 * (row["novel_to_asci_anchor"] / 25.0) + 0.2 * row["particle_valid_rate"]
        score_rows.append({"candidate_id": candidate_id, "prospective_score": score, "weights": {"support": 0.5, "novelty": 0.3, "validity": 0.2}, "qualifies_for_validation": row["unique_valid"] >= 3 and row["novel_to_asci_anchor"] >= 3 and row["strict_no_fallback_gain_Eh"] is not None and row["strict_no_fallback_gain_Eh"] > 0})
    payload = {"schema_version": 1, "target": "Helios-1E", "anchor_method": "ASCI", "anchor_size": len(anchor), "rows": rows, "prospective_finalist_scores": score_rows, "replication": "not_run"}
    (OUT / "helios_1e_analysis.json").write_text(json.dumps(payload, indent=2, default=lambda value: value.item() if hasattr(value, "item") else str(value)) + "\n", encoding="utf-8")
    (OUT / "helios_1e_analysis.md").write_text("# Helios-1E analysis\n\nSmoke and discovery jobs are reported separately. Raw support, novelty, and strict no-fallback gains are calculated per job; pooled support is secondary. Finalist weights were frozen prospectively as support 0.5, novelty 0.3, validity 0.2.\n", encoding="utf-8")
    print(json.dumps({"discovery_candidates": len(score_rows), "scores": score_rows}, default=lambda value: value.item() if hasattr(value, "item") else str(value)))
    return 0


if __name__ == "__main__": raise SystemExit(main())
