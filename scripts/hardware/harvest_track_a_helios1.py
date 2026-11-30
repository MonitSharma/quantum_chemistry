"""Non-blocking status checker & harvester for queued Track A Quantinuum Helios-1 hardware jobs.

Reads `results/hardware_track_a_helios1/latest_submitted_jobs.json`, queries Nexus for the status
of both Track A1 (72q [4Fe-4S]) and Track A2 (40q [2Fe-2S] S+H phase interference) jobs, and
downloads + decodes raw `.npz` bitstrings & physics summaries for every COMPLETED job.

Usage:
  .venv/Scripts/python.exe scripts/hardware/harvest_track_a_helios1.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))
sys.path.insert(0, str(ROOT / "scripts/fe2s2_swarm"))

from helios2e_runner import parse_qir_labeled_results  # noqa: E402
from run_helios_4fe4s_nexus import analyze_samples, parse_qir_result_tsv  # noqa: E402
from run_track_a_helios1 import extract_40q_interference, sha256_file  # noqa: E402


def main() -> int:
    out_dir = ROOT / "results/hardware_track_a_helios1"
    rec_path = out_dir / "latest_submitted_jobs.json"
    summary = json.loads(rec_path.read_text(encoding="utf-8"))

    import qnexus as qnx

    print(f"Nexus domain: {qnx.config.CONFIG.domain} | project: {summary['project']}")
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    any_completed = False

    for key, tag in (("track_a1_fe4s4_72q", "a1"), ("track_a2_fe2s2_40q_im", "a2")):
        rec = summary["experiments"].get(key)
        if not rec or not rec.get("submitted_hw_job_id"):
            continue
        jid = rec["submitted_hw_job_id"]
        job = qnx.jobs.get(id=jid)
        st = qnx.jobs.status(job)
        cost = None
        try:
            cost = qnx.jobs.cost(job)
        except Exception:
            pass
        print(
            f"[{key}] job_id={jid} status={st.status} qpos={getattr(st, 'queue_position', None)} "
            f"cost_hqc={cost} err={getattr(st, 'error_detail', None)}"
        )
        rec["helios1_hw"] = dict(
            system_name="Helios-1",
            target_region=summary.get("target_region", "us"),
            job_id=jid,
            status=str(st.status),
            queue_position=getattr(st, "queue_position", None),
            error_detail=getattr(st, "error_detail", None),
            cost_hqc=float(cost) if cost is not None else None,
            checked_utc=datetime.now(timezone.utc).isoformat(),
        )
        if "COMPLETED" not in str(st.status):
            continue

        any_completed = True
        res_ref = qnx.jobs.results(job)[0]
        res_obj = res_ref.download_result()
        if tag == "a1":
            alphas, betas, counts, pmeta = parse_qir_result_tsv(res_obj, return_meta=True)
            npz_path = out_dir / f"track_a1_fe4s4_72q_helios1_{ts}.npz"
            np.savez_compressed(npz_path, alphas=alphas, betas=betas, counts=counts)
            diag = analyze_samples(alphas, betas, counts, rec["occ_a_ref"], rec["occ_b_ref"], rec["fragments"])
            szm = np.asarray(diag["frag_sz_sz_corr"], dtype=float)
            pscores = {
                "12_34": round(float(szm[0, 1] + szm[2, 3]), 4),
                "13_24": round(float(szm[0, 2] + szm[1, 3]), 4),
                "14_23": round(float(szm[0, 3] + szm[1, 2]), 4),
            }
            diag["pair_scores"] = pscores
            diag["inferred_pairing"] = max(pscores, key=pscores.get)
            rec["parse_meta"] = pmeta
            rec["raw_shots_npz"] = str(npz_path)
            rec["raw_shots_sha256"] = sha256_file(npz_path)
            rec["physics"] = diag
            print(
                f"  -> HARVESTED A1: survival={diag['joint_in_sector_frac']*100:.2f}% "
                f"pairing={diag['inferred_pairing']} scores={pscores} cost={cost} HQC"
            )
        else:
            raw_txt = res_obj.results if hasattr(res_obj, "results") else str(res_obj)
            shots_arr = parse_qir_labeled_results(raw_txt, n_qubits=40)
            npz_path = out_dir / f"track_a2_fe2s2_40q_im_helios1_{ts}.npz"
            np.savez_compressed(npz_path, shots=shots_arr)
            phys = extract_40q_interference(shots_arr, 14, 14, 15, 15, norb=20, n_occ=15)
            rec["raw_shots_npz"] = str(npz_path)
            rec["raw_shots_sha256"] = sha256_file(npz_path)
            rec["physics"] = phys
            print(
                f"  -> HARVESTED A2: 2*Im(c_HF* c_Dk) = {phys['cross_est']:+.4f} +/- {phys['cross_se']:.4f} "
                f"(z={phys['z_vs_zero_sigma']:.2f} sigma, n+={phys['n_plus']}, n-={phys['n_minus']}, "
                f"core_surv={phys['core_spectator_survival_frac']*100:.1f}%, cost={cost} HQC)"
            )

    summary["last_harvest_check_utc"] = datetime.now(timezone.utc).isoformat()
    rec_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if any_completed:
        out_final = out_dir / f"track_a_helios1_harvested_{ts}.json"
        out_final.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print("Wrote harvested report:", out_final)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
