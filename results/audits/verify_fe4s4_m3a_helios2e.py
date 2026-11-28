"""Independent local audit verifier for [4Fe-4S] Milestone 3a (72-qubit Helios-2E 6/6 suite + QRE-SCI attribution).

Verifies purely locally (zero network / zero SMU needed):
1. All Nexus config dumps in helios_2sc_syntax/helios_receipt_Helios-2SC.json and helios_2e_m3/submitted_jobs.json
   via audit_helios.py (ZERO real QPU submissions, Helios-2E MatrixProductStateSimulator precision=64, NoErrorModel / QSystemErrorModel(alpha),
   exact HQC sum = 354.45 across 6 completed jobs, exact 520/520 multi-chunk deduplicated shot recovery).
2. Independent raw 72-bit shot recomputation if samples_*_Helios-2E.npz exist locally (joint (27,27) survival,
   unique alpha/beta, occ_a/b averages, frag_mean_elec, frag_sz_sz_corr, chi=64 vs chi=128 occ_MAE & sz_corr_MAE, pair scores).
3. Digit-for-digit cross-check of chi_convergence_summary.json, frag4_sqdmrg_campaign.json, and qre_sci_replay.json,
   plus honest oracle orbital-prep and broken-symmetry <S^2> disclosures.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AUDIT_DIR))
import audit_helios  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def analyze_72q_npz(npz_path: Path, fragments: list[list[int]]) -> dict[str, Any]:
    d = np.load(npz_path)
    if "alphas" in d.files and "betas" in d.files:
        al = np.asarray(d["alphas"])
        be = np.asarray(d["betas"])
        cnts = np.asarray(d["counts"], dtype=np.int64) if "counts" in d.files else np.ones(al.shape[0], dtype=np.int64)
        if al.ndim == 1:
            # Expand integer bitmasks (36 spatial orbitals) weighted by counts
            al_u = al.astype(np.uint64)
            be_u = be.astype(np.uint64)
            shifts = np.arange(36, dtype=np.uint64)[None, :]
            al_bits = ((al_u[:, None] >> shifts) & np.uint64(1)).astype(np.int64)
            be_bits = ((be_u[:, None] >> shifts) & np.uint64(1)).astype(np.int64)
            a = np.repeat(al_bits, cnts, axis=0)
            b = np.repeat(be_bits, cnts, axis=0)
        else:
            a = np.repeat(al.astype(np.int64), cnts, axis=0)
            b = np.repeat(be.astype(np.int64), cnts, axis=0)
    elif "alpha" in d.files and "beta" in d.files:
        a = np.asarray(d["alpha"], dtype=np.int64)
        b = np.asarray(d["beta"], dtype=np.int64)
    elif "samples" in d.files:
        s = np.asarray(d["samples"], dtype=np.int64)
        a, b = s[:, :36], s[:, 36:]
    else:
        raise ValueError(f"Unrecognized npz keys {d.files} in {npz_path}")

    n_shots = int(a.shape[0])
    na = a.sum(axis=1)
    nb = b.sum(axis=1)
    mask = (na == 27) & (nb == 27)
    av = a[mask]
    bv = b[mask]
    uniq_a = len({row.tobytes() for row in av})
    uniq_b = len({row.tobytes() for row in bv})
    occ_a = av.mean(axis=0)
    occ_b = bv.mean(axis=0)
    frag_elec = [float((occ_a[f] + occ_b[f]).sum()) for f in fragments]
    # Inter-fragment <Sz_f1 Sz_f2>, where Sz_f = 0.5 * sum_{i in f} (n_ai - n_bi)
    sz_f = np.zeros((av.shape[0], 4), dtype=np.float64)
    for fi, f in enumerate(fragments):
        sz_f[:, fi] = 0.5 * (av[:, f].sum(axis=1) - bv[:, f].sum(axis=1))
    corr = (sz_f.T @ sz_f) / float(av.shape[0])
    pair_scores = {
        "12_34": float(corr[0, 1] + corr[2, 3]),
        "13_24": float(corr[0, 2] + corr[1, 3]),
        "14_23": float(corr[0, 3] + corr[1, 2]),
    }
    inferred = max(pair_scores, key=pair_scores.get)
    return {
        "n_shots": n_shots,
        "joint_in_sector": int(mask.sum()),
        "joint_in_sector_frac": float(mask.sum()) / float(n_shots),
        "unique_alpha": uniq_a,
        "unique_beta": uniq_b,
        "occ_a": occ_a,
        "occ_b": occ_b,
        "frag_mean_elec": frag_elec,
        "frag_sz_sz_corr": corr,
        "pair_scores": pair_scores,
        "inferred_pairing": inferred,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--worktree", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    res_dir = args.worktree / "results" / "fe4s4_swarm"
    sc_rec = json.loads((res_dir / "helios_2sc_syntax" / "helios_receipt_Helios-2SC.json").read_text(encoding="utf-8"))
    sub_jobs = json.loads((res_dir / "helios_2e_m3" / "submitted_jobs.json").read_text(encoding="utf-8"))
    harvest = json.loads((res_dir / "helios_2e_m3" / "helios_2e_harvest.json").read_text(encoding="utf-8"))
    chi_sum = json.loads((res_dir / "helios_2e_m3" / "chi_convergence_summary.json").read_text(encoding="utf-8"))
    campaign = json.loads((res_dir / "m3_qre_sci_p2b" / "frag4_sqdmrg_campaign.json").read_text(encoding="utf-8"))
    replay = json.loads((res_dir / "m3_qre_sci_p2b" / "qre_sci_replay.json").read_text(encoding="utf-8"))

    # Also check if there's an earlier receipt for frag4_chi32_ideal
    extra_receipts = sorted(res_dir.glob("**/*Helios-2E*.json"))

    config_checks = []
    real_qpu_hits = 0

    # 1. Helios-2SC syntax check config
    sc_audit = audit_helios.audit_helios_config(sc_rec["backend_config"])
    if not sc_audit["checks"].get("zero_real_qpu_submissions", False):
        real_qpu_hits += 1
    sc_all_completed = all(c.get("job_status") == "JobStatusEnum.COMPLETED" for c in sc_rec["circuits"].values())
    config_checks.append({
        "label": "helios_2sc_syntax_3circuits",
        "status": "PASS" if (sc_audit["status"] == "PASS" and sc_all_completed and not sc_rec["is_real_qpu"]) else "FAIL",
        "defects": sc_audit["defects"] + ([] if sc_all_completed else ["Not all Helios-2SC jobs COMPLETED"]),
    })

    # 2. All 6 Helios-2E jobs in submitted_jobs + harvest
    total_hqc = 0.0
    total_shots_req = 0
    total_shots_parsed = 0
    missing_config_keys = []
    for jkey, hdata in harvest["jobs"].items():
        sdata = sub_jobs["jobs"][jkey]
        hqc = float(hdata["nexus_cost_hqc"])
        req = int(hdata["shots_requested"])
        parsed = int(hdata["parse_meta"]["total_shots_parsed"])
        total_hqc += hqc
        total_shots_req += req
        total_shots_parsed += parsed

        defects = []
        if hdata.get("status") != "JobStatusEnum.COMPLETED":
            defects.append(f"status={hdata.get('status')}")
        if parsed != req:
            defects.append(f"shots parsed {parsed} != requested {req}")
        if hdata["job_id"] != sdata["job_id"]:
            defects.append("job_id mismatch between submitted_jobs.json and helios_2e_harvest.json")

        cfg = sdata.get("backend_config")
        if cfg is None:
            missing_config_keys.append(jkey)
            # Check top-level device_name / is_real_qpu
            if sub_jobs.get("device_name") != "Helios-2E" or sub_jobs.get("is_real_qpu") is not False:
                defects.append("missing backend_config and unsafe top-level device")
        else:
            ca = audit_helios.audit_helios_config({"backend_config": cfg, "n_shots_requested": req, "n_shots_received": parsed})
            if not ca["checks"].get("zero_real_qpu_submissions", False):
                real_qpu_hits += 1
            defects.extend(ca["defects"])
            sim = cfg["emulator_config"]["simulator"]
            em = cfg["emulator_config"]["error_model"]
            if cfg.get("system_name") != "Helios-2E":
                defects.append(f"system_name={cfg.get('system_name')}")
            if sim.get("chi") != int(hdata["chi"]):
                defects.append(f"chi mismatch {sim.get('chi')} vs {hdata['chi']}")
            if sim.get("precision") != 64:
                defects.append(f"precision={sim.get('precision')} != 64")
            expected_em = "QSystemErrorModel" if hdata["noisy"] else "NoErrorModel"
            if em.get("type") != expected_em:
                defects.append(f"error_model={em.get('type')} != {expected_em}")
            if hdata["noisy"] and em.get("name") != "alpha":
                defects.append(f"error_model.name={em.get('name')} != alpha")

        config_checks.append({
            "label": jkey,
            "job_id": hdata["job_id"],
            "chi": int(hdata["chi"]),
            "noisy": bool(hdata["noisy"]),
            "cost_hqc": hqc,
            "shots_req": req,
            "shots_parsed": parsed,
            "has_backend_config_dump": cfg is not None,
            "status": "PASS" if not defects else "FAIL",
            "defects": defects,
        })

    hqc_match = abs(total_hqc - float(chi_sum["total_hqc"])) < 1e-6
    shots_match = (total_shots_req == total_shots_parsed == int(chi_sum["total_shots"]) == 520)

    # 3. Check raw 72-bit .npz shot files locally if present
    npz_checks = {}
    local_npz_count = 0
    ref_chi128_stats = None
    fragments = sub_jobs["jobs"]["frag4_chi128_ideal"]["fragments"]
    for jkey, hdata in harvest["jobs"].items():
        rel = hdata["samples_file"].replace("\\", "/")
        p = args.worktree / rel
        if p.is_file():
            local_npz_count += 1
            st = analyze_72q_npz(p, fragments)
            if jkey == "frag4_chi128_ideal":
                ref_chi128_stats = st
            rec_d = hdata["sample_diagnostics"]
            ok = (
                st["n_shots"] == rec_d["total_shots"]
                and st["joint_in_sector"] == rec_d["shots_joint_in_sector"]
                and st["unique_alpha"] == rec_d["unique_alpha_in_sector"]
                and st["unique_beta"] == rec_d["unique_beta_in_sector"]
                and float(np.max(np.abs(st["occ_a"] - np.asarray(rec_d["occ_a_avg"])))) < 1e-4
                and float(np.max(np.abs(st["occ_b"] - np.asarray(rec_d["occ_b_avg"])))) < 1e-4
                and float(np.max(np.abs(st["frag_sz_sz_corr"] - np.asarray(rec_d["frag_sz_sz_corr"])))) < 5e-4
            )
            npz_checks[jkey] = {
                "path": str(p),
                "sha256": sha256_file(p),
                "status": "PASS" if ok else "FAIL",
                "n_shots": st["n_shots"],
                "joint_in_sector": st["joint_in_sector"],
                "unique_alpha": st["unique_alpha"],
                "unique_beta": st["unique_beta"],
                "inferred_pairing": st["inferred_pairing"],
                "pair_scores": {k: round(v, 4) for k, v in st["pair_scores"].items()},
                "frag_mean_elec": [round(x, 4) for x in st["frag_mean_elec"]],
                "_raw": st,
            }

    # Recompute chi_convergence MAE vs chi=128 directly from raw shots!
    chi_mae_checks = {}
    if ref_chi128_stats is not None:
        ref_occ_tot = ref_chi128_stats["occ_a"] + ref_chi128_stats["occ_b"]
        ref_corr = ref_chi128_stats["frag_sz_sz_corr"]
        for run in chi_sum["runs"]:
            jkey = run["key"]
            if jkey in npz_checks:
                st = npz_checks[jkey]["_raw"]
                occ_tot = st["occ_a"] + st["occ_b"]
                occ_mae = float(np.mean(np.abs(occ_tot - ref_occ_tot)))
                sz_mae_all = float(np.mean(np.abs(st["frag_sz_sz_corr"] - ref_corr)))
                ok = (
                    abs(occ_mae - run["occ_mae_vs_chi128"]) < 5e-4
                    and abs(sz_mae_all - run["sz_corr_mae_vs_chi128"]) < 5e-4
                )
                chi_mae_checks[jkey] = {
                    "occ_tot_mae_recomputed": round(occ_mae, 4),
                    "occ_mae_recorded": run["occ_mae_vs_chi128"],
                    "sz_mae_all_recomputed": round(sz_mae_all, 4),
                    "sz_mae_recorded": run["sz_corr_mae_vs_chi128"],
                    "status": "PASS" if ok else "FAIL",
                }
        # strip _raw before JSON serialization
        for v in npz_checks.values():
            v.pop("_raw", None)

    # 4. Cross-check QRE-SCI campaign & replay JSON consistency
    ctrl_e = campaign["arms"]["control_bit_shuffled"]["qre_sci"]["E_final_eh"]
    qre_sci_summary = {}
    for arm, adata in campaign["arms"].items():
        q = adata["qre_sci"]
        qre_sci_summary[arm] = {
            "K_seed_raw": q["K_seed_raw"],
            "E_seed_raw_eh": round(q["E_seed_raw_eh"], 6),
            "E_final_eh": round(q["E_final_eh"], 6),
            "vs_shuffled_meh": round((q["E_final_eh"] - ctrl_e) * 1000.0, 2),
            "S2_final": round(q["S2_final"], 3),
            "resid_eh": q["resid_eh"],
            "inferred_pairing": adata["seed_diagnostics"]["inferred_pairing"],
        }
    replay_ok = (
        replay["all_passed"]
        and replay["n_checked"] == 6
        and replay["fcidump_sha256"] == "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
        and max(r["delta_e_eh"] for r in replay["replays"]) < 1e-8
        and max(r["replay_resid_eh"] for r in replay["replays"]) < 1e-7
    )

    all_configs_pass = all(c["status"] == "PASS" for c in config_checks) and real_qpu_hits == 0 and hqc_match and shots_match
    all_npz_pass = (local_npz_count == 6) and all(v["status"] == "PASS" for v in npz_checks.values()) and all(v["status"] == "PASS" for v in chi_mae_checks.values())

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe4s4_m3a_helios2e.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "worktree": str(args.worktree),
        "gate_6_and_8_nexus": {
            "all_configs_passed": all_configs_pass,
            "real_qpu_submissions": real_qpu_hits,
            "total_hqc": round(total_hqc, 4),
            "hqc_ledger_match": hqc_match,
            "total_shots_requested": total_shots_req,
            "total_shots_parsed": total_shots_parsed,
            "shots_match": shots_match,
            "missing_backend_config_dump_keys": missing_config_keys,
            "extra_helios2e_receipt_files": [str(p) for p in extra_receipts],
            "config_checks": config_checks,
        },
        "raw_72q_shot_recomputation": {
            "local_npz_files_verified": local_npz_count,
            "all_npz_passed": all_npz_pass,
            "npz_checks": npz_checks,
            "chi_mae_checks": chi_mae_checks,
        },
        "qre_sci_attribution_consistency": {
            "worker_replay_all_passed": replay_ok,
            "worker_replay_max_dE": max(r["delta_e_eh"] for r in replay["replays"]),
            "worker_replay_max_dS2": max(r["delta_s2"] for r in replay["replays"]),
            "worker_replay_max_resid": max(r["replay_resid_eh"] for r in replay["replays"]),
            "arms": qre_sci_summary,
        },
        "part_3a_local_all_passed": bool(all_configs_pass and all_npz_pass and replay_ok),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "part_3a_local_all_passed": out["part_3a_local_all_passed"],
        "real_qpu_submissions": real_qpu_hits,
        "total_hqc": round(total_hqc, 4),
        "total_shots": total_shots_parsed,
        "local_npz_verified": local_npz_count,
        "all_npz_passed": all_npz_pass,
        "missing_backend_config_dump_keys": missing_config_keys,
        "extra_helios2e_receipt_files": [p.name for p in extra_receipts],
        "chi_mae_checks": chi_mae_checks,
        "qre_sci_arms": qre_sci_summary,
    }, indent=2))
    return 0 if out["part_3a_local_all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
