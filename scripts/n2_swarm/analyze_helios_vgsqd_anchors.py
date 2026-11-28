"""Summarize all 12 completed 56-qubit N2 Helios-2E jobs (chi ladder + 4-geometry QRE vs LUCJ anchors).

Verifies zero real QPU submissions, computes exact shot retention, distinct determinants,
unique half-strings, and VGSQD cross-geometry pool union sizes across (1.10, 1.50, 2.00, 3.00 A).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def inspect_samples(npz_path: Path) -> dict:
    with np.load(npz_path) as Z:
        a = np.asarray(Z["alpha"], dtype=np.int64)
        b = np.asarray(Z["beta"], dtype=np.int64)
    dets = {(int(x), int(y)) for x, y in zip(a.tolist(), b.tolist())}
    halfs = set(a.tolist()) | set(b.tolist())
    # Verify exact (7a, 7b) on every single sample
    assert all(bin(int(x)).count("1") == 7 for x in a.tolist()), f"Bad N_alpha in {npz_path}"
    assert all(bin(int(y)).count("1") == 7 for y in b.tolist()), f"Bad N_beta in {npz_path}"
    return {
        "n_valid_shots": int(len(a)),
        "distinct_dets": len(dets),
        "distinct_half_strings": len(halfs),
        "half_strings": sorted(halfs),
    }


def main() -> int:
    base = Path("results/n2_swarm/helios_vgsqd")
    manifest = json.loads((base / "BATCH_JOB_MANIFEST.json").read_text(encoding="utf-8"))
    jobs_out = []
    qre_pools = {}
    lucj_pools = {}
    total_hqc = 0.0
    total_shots = 0
    total_valid = 0

    for j in manifest["jobs"]:
        assert j["system_name"] == "Helios-2E"
        assert j["qpu_submitted"] is False
        assert "COMPLETED" in str(j["job_status"])
        npz_path = base / j["samples_npz"]
        info = inspect_samples(npz_path)
        total_hqc += float(j["job_cost_hqc"])
        total_shots += int(j["n_shots_requested"])
        total_valid += int(info["n_valid_shots"])
        if j["group"] == "anchors":
            if "qre" in j["ansatz"]:
                qre_pools[j["geometry"]] = set(info["half_strings"])
            elif "lucj" in j["ansatz"]:
                lucj_pools[j["geometry"]] = set(info["half_strings"])
        jobs_out.append({
            "name": j["name"],
            "group": j["group"],
            "geometry": j["geometry"],
            "ansatz": j["ansatz"],
            "system_name": j["system_name"],
            "qpu_submitted": False,
            "mps_chi": j["mps_chi"],
            "noisy_simulation": j["noisy_simulation"],
            "execute_job_id": j["execute_job_id"],
            "n_shots_requested": j["n_shots_requested"],
            "n_valid_shots": info["n_valid_shots"],
            "retention_rate": round(info["n_valid_shots"] / j["n_shots_requested"], 5),
            "distinct_dets": info["distinct_dets"],
            "distinct_half_strings": info["distinct_half_strings"],
            "n_2q_gates": j["rebased_circuit"]["n_2q_gates"],
            "depth": j["rebased_circuit"]["depth"],
            "job_cost_hqc": j["job_cost_hqc"],
            "samples_npz": j["samples_npz"],
            "samples_sha256": j["samples_sha256"],
        })

    qre_union = set().union(*qre_pools.values())
    lucj_union = set().union(*lucj_pools.values())
    summary = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "system_name": "Helios-2E",
        "real_qpu_submissions": 0,
        "n_jobs_completed": len(jobs_out),
        "total_shots_requested": total_shots,
        "total_valid_shots": total_valid,
        "total_hqc": round(total_hqc, 4),
        "vgsqd_pool_stats": {
            "anchor_geometries": sorted(qre_pools.keys()),
            "qre_per_geom_half_strings": {k: len(v) for k, v in sorted(qre_pools.items())},
            "qre_pooled_union_half_strings": len(qre_union),
            "qre_pooled_union_grid_dim": len(qre_union) ** 2,
            "lucj_per_geom_half_strings": {k: len(v) for k, v in sorted(lucj_pools.items())},
            "lucj_pooled_union_half_strings": len(lucj_union),
            "qre_vs_lucj_overlap": len(qre_union & lucj_union),
        },
        "jobs": jobs_out,
    }
    out_path = base / "HELIOS2E_COMPLETE_12JOB_SUMMARY.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["vgsqd_pool_stats"], indent=2))
    print(f"Wrote {out_path} ({len(jobs_out)}/12 jobs, {total_shots} shots, {total_hqc:.2f} HQC, 0 real QPU)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
