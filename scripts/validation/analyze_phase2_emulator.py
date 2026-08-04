"""Analyze phase-two emulator samples independently, without pooled-only claims."""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

OUT = ROOT / "results" / "budget_sqd_2fe2s"
LEDGER = OUT / "emulator_budget_ledger_phase2.json"


def _anchor() -> list[Determinant]:
    support = json.loads((OUT / "proposal_supports.json").read_text(encoding="utf-8"))
    row = next(item for item in support["records"] if item["method"] == "asci")
    return [Determinant(int(item["alpha"]), int(item["beta"])) for item in row["determinants"][:99]]


def _record(job: dict, anchor: list[Determinant], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    samples = np.asarray(np.load(ROOT / job["sample_path"])["samples"], dtype=bool)
    valid = [det for row in samples if (det := Determinant.from_bool_array(row)).is_valid(15, 15)]
    unique = sorted(set(valid), key=lambda det: (det.alpha, det.beta))
    counts = Counter(valid)
    total = max(len(valid), 1)
    entropy = -sum((n / total) * math.log2(n / total) for n in counts.values())
    novel = [det for det in unique if det not in set(anchor)]
    base = solve_exact_joint_subspace(anchor, h1e, eri, ecore, (15, 15))
    additions = novel[:10]
    final = solve_exact_joint_subspace(anchor + additions, h1e, eri, ecore, (15, 15))
    return {
        "job_identity": job["job_identity"], "candidate_id": job["candidate_id"],
        "purpose": job["purpose"], "independent_label": job["independent_label"],
        "shots": job["shots"], "predicted_hqc": job["predicted_hqc"],
        "actual_hqc": job["actual_hqc"], "confidence_percent": job["confidence_percent"],
        "particle_valid_rate": len(valid) / max(len(samples), 1), "valid_count": len(valid),
        "unique_valid": len(unique), "duplicate_rate": 1.0 - len(unique) / total,
        "empirical_entropy_bits": entropy, "novel_to_asci_anchor": len(novel),
        "valid_support_hash": hash_determinant_set(unique),
        "valid_determinants": [{"alpha": d.alpha, "beta": d.beta} for d in unique],
        "supported_r": len(additions),
        "strict_no_fallback_gain_Eh": base.variational_energy - final.variational_energy,
        "solver_residual": final.residual_norm,
        "raw_response_sha256": job["raw_response_sha256"], "sample_sha256": job["sample_sha256"],
    }


def main() -> int:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    npz = np.load(OUT / "../fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    anchor = _anchor()
    rows = [_record(job, anchor, npz["h1e"], npz["eri"], float(npz["ecore"]))
            for job in ledger.get("jobs", []) if job.get("status") == "completed"]
    payload = {
        "schema_version": 1, "target": "Helios-1E", "anchor_method": "ASCI",
        "anchor_size": len(anchor), "rows": rows,
        "positive_generation_2_100_shot": bool(sum(
            row["shots"] == 100 and row["candidate_id"] == "generation_2_hybrid_angle_3"
            and row["strict_no_fallback_gain_Eh"] > 0 for row in rows
        ) >= 3),
        "physical_jobs_submitted": ledger.get("physical_jobs_submitted", 0),
    }
    (OUT / "phase2_replication_analysis.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = ["# Phase-two emulator replication analysis", "", "Rows are analyzed independently; no pooled support claim is made.", ""]
    for row in rows:
        lines.append(f"- `{row['independent_label']}`: {row['shots']} shots, valid rate {row['particle_valid_rate']:.3f}, unique {row['unique_valid']}, strict gain {row['strict_no_fallback_gain_Eh']:.8g} Eh")
    lines.append("")
    lines.append(f"Generation-2 100-shot gate: `{payload['positive_generation_2_100_shot']}` (at least 3 positive jobs).")
    (OUT / "phase2_replication_analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"completed_rows": len(rows), "generation_2_100_positive": payload["positive_generation_2_100_shot"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
