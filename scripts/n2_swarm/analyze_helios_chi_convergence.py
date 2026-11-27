"""Analyze 56-qubit N2 Helios-2E MPS chi convergence & noisy QSystemErrorModel calibration.

Reads harvested receipts and *_samples.npz under `results/n2_swarm/helios_vgsqd/chi_ladder/`
and computes:
  - Particle-number retention rate `(N_a=7, N_b=7)` per (chi, error_model)
  - Distinct valid determinants & unique half-strings sampled
  - Spin-summed 28-orbital occupation marginals & max/L2 deviation vs reference (`chi=128` noiseless)
  - Distribution total variation distance (TVD) & top-k support overlap vs reference
  - Exact HQC & circuit resource ledger (`real_qpu_submissions = 0` strictly verified)
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def load_sample_distribution(npz_path: Path, norb: int = 28) -> dict:
    with np.load(npz_path) as Z:
        alpha = np.asarray(Z["alpha"], dtype=np.int64)
        beta = np.asarray(Z["beta"], dtype=np.int64)
    n_valid = len(alpha)
    counts = Counter((int(a), int(b)) for a, b in zip(alpha.tolist(), beta.tolist()))
    probs = {k: v / max(1, n_valid) for k, v in counts.items()}
    # Spin-summed orbital occupation marginals (0..2)
    occ = np.zeros(norb, dtype=np.float64)
    if n_valid > 0:
        for p in range(norb):
            occ[p] = float(np.mean(((alpha >> p) & 1) + ((beta >> p) & 1)))
    half_strings = set(alpha.tolist()) | set(beta.tolist())
    return {
        "n_valid": n_valid,
        "distinct_dets": len(counts),
        "distinct_half_strings": len(half_strings),
        "probs": probs,
        "occ_marginals": occ,
    }


def total_variation_distance(p: dict, q: dict) -> float:
    keys = set(p.keys()) | set(q.keys())
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def analyze_chi_ladder(chi_dir: Path, out_json: Path, norb: int = 28) -> dict:
    receipts = sorted(chi_dir.glob("*_receipt.json"))
    entries = []
    dists = {}
    for rp in receipts:
        rec = json.loads(rp.read_text(encoding="utf-8"))
        assert rec.get("system_name") == "Helios-2E", f"Non-emulator receipt: {rec.get('system_name')}"
        assert rec.get("qpu_submitted") is False, "QPU submission flag must be False"
        npz_path = chi_dir / Path(rec["samples_npz"]).name
        dist = load_sample_distribution(npz_path, norb=norb)
        name = rec["name"]
        dists[name] = dist
        entries.append({
            "name": name,
            "execute_job_id": rec["execute_job_id"],
            "system_name": rec["system_name"],
            "qpu_submitted": rec["qpu_submitted"],
            "mps_chi": rec["mps_chi"],
            "noisy_simulation": rec["noisy_simulation"],
            "n_shots_requested": rec["n_shots_requested"],
            "job_cost_hqc": rec["job_cost_hqc"],
            "n_qubits": rec["rebased_circuit"]["n_qubits"],
            "n_2q_gates": rec["rebased_circuit"]["n_2q_gates"],
            "depth": rec["rebased_circuit"]["depth"],
            "qir_bitcode_sha256": rec["rebased_circuit"]["qir_bitcode_sha256"],
            "samples_sha256": rec["samples_sha256"],
            "valid_shots": rec["shot_stats"]["valid_shots"],
            "retention_rate": rec["shot_stats"]["retention_rate"],
            "distinct_dets": dist["distinct_dets"],
            "distinct_half_strings": dist["distinct_half_strings"],
            "occ_marginals": [round(float(x), 5) for x in dist["occ_marginals"].tolist()],
        })

    # Choose highest noiseless chi available as reference
    noiseless = [e for e in entries if not e["noisy_simulation"]]
    ref_entry = max(noiseless, key=lambda e: int(e["mps_chi"])) if noiseless else entries[0]
    ref_dist = dists[ref_entry["name"]]

    for e in entries:
        d = dists[e["name"]]
        e["vs_ref_name"] = ref_entry["name"]
        e["tvd_vs_ref"] = round(total_variation_distance(d["probs"], ref_dist["probs"]), 5)
        diff_occ = np.abs(d["occ_marginals"] - ref_dist["occ_marginals"])
        e["marginal_max_abs_diff"] = round(float(diff_occ.max()), 5)
        e["marginal_l2_diff"] = round(float(np.linalg.norm(diff_occ)), 5)
        overlap = sum(v for k, v in d["probs"].items() if k in ref_dist["probs"])
        e["prob_mass_in_ref_support"] = round(float(overlap), 5)

    entries.sort(key=lambda e: (bool(e["noisy_simulation"]), int(e["mps_chi"])))
    summary = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "geometry": "2.00A",
        "system_name": "Helios-2E",
        "real_qpu_submissions": 0,
        "reference_run": ref_entry["name"],
        "n_completed_runs": len(entries),
        "total_hqc": round(sum(float(e["job_cost_hqc"] or 0.0) for e in entries), 4),
        "runs": entries,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chi-dir", default="results/n2_swarm/helios_vgsqd/chi_ladder")
    ap.add_argument("--out-json", default="results/n2_swarm/helios_vgsqd/chi_convergence_summary.json")
    args = ap.parse_args()
    res = analyze_chi_ladder(Path(args.chi_dir), Path(args.out_json))
    print(f"Analyzed {res['n_completed_runs']} Helios-2E chi runs (ref={res['reference_run']}, total_hqc={res['total_hqc']}):")
    for r in res["runs"]:
        print(
            f"  {r['name']:32s} chi={r['mps_chi']:3d} noisy={str(r['noisy_simulation']):5s} "
            f"ret={r['retention_rate']:.3f} dets={r['distinct_dets']:3d} "
            f"tvd={r['tvd_vs_ref']:.4f} marg_max={r['marginal_max_abs_diff']:.4f} hqc={r['job_cost_hqc']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
