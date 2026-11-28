"""Independent local audit verifier for N2 Milestone 4 Part A (56q Helios-2E 12/12 suite + chi calibration + VGSQD + Mixed Estimator).

Verifies purely locally (zero network / zero SMU needed):
1. All 6 artifact SHA-256 hashes in m4_part_a_cert.json.
2. All 20 Nexus receipt files (8 syntax Helios-2SC + 4 chi_ladder Helios-2E + 8 anchor Helios-2E) via audit_helios.py:
   ZERO real QPU submissions, HeliosConfig + MatrixProductStateSimulator(precision=64, seed=None), exact chi & error model,
   exact 1,600/1,600 shots requested/parsed, exact 949.28 HQC sum.
3. All 12 raw 56-bit *_samples.npz files: SHA-256 match, exact popcount (N_alpha=7, N_beta=7) on every valid shot,
   exact distinct_dets & distinct_half_strings, exact chi-ladder TVD/marginal_max/prob_mass_in_ref_support vs chi=128,
   and exact VGSQD cross-geometry union sizes (26 QRE, 17 LUCJ, 17/17 overlap).
4. Cross-check of m4_vgsqd_1p10_part_a.json and m4_mixed_estimator_1p10_1p50.json, including explicit audit of
   non-variational ambient-Hamiltonian overshoot (E_mix < ambient_gs_eh).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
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


def analyze_n2_npz(npz_path: Path, norb: int = 28, na: int = 7, nb: int = 7) -> dict[str, Any]:
    d = np.load(npz_path)
    al = np.asarray(d["alpha"], dtype=np.int64)
    be = np.asarray(d["beta"], dtype=np.int64)
    n_shots_req = int(d["n_shots"])
    assert al.shape == be.shape and al.ndim == 1
    n_valid = int(al.shape[0])

    # Verify every retained shot is strictly in (na=7, nb=7) within 28 orbitals
    al_u = al.astype(np.uint64)
    be_u = be.astype(np.uint64)
    shifts = np.arange(norb, dtype=np.uint64)[None, :]
    al_bits = ((al_u[:, None] >> shifts) & np.uint64(1)).astype(np.int64)
    be_bits = ((be_u[:, None] >> shifts) & np.uint64(1)).astype(np.int64)
    sector_ok = bool(
        np.all(al_bits.sum(axis=1) == na)
        and np.all(be_bits.sum(axis=1) == nb)
        and np.all((al_u >> np.uint64(norb)) == 0)
        and np.all((be_u >> np.uint64(norb)) == 0)
    )
    dets = list(zip(al.tolist(), be.tolist()))
    det_counts = Counter(dets)
    half_strings = set(al.tolist()) | set(be.tolist())
    occ_marginals = (al_bits.mean(axis=0) + be_bits.mean(axis=0)) if n_valid > 0 else np.zeros(norb)
    return {
        "n_shots_req": n_shots_req,
        "n_valid": n_valid,
        "retention_rate": float(n_valid) / float(n_shots_req) if n_shots_req else 0.0,
        "sector_ok": sector_ok,
        "distinct_dets": len(det_counts),
        "distinct_half_strings": len(half_strings),
        "half_strings": half_strings,
        "det_counts": det_counts,
        "occ_marginals": occ_marginals,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--worktree", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    hv_dir = args.worktree / "results" / "n2_swarm" / "helios_vgsqd"
    cert = json.loads((hv_dir / "m4_part_a_cert.json").read_text(encoding="utf-8"))
    summary12 = json.loads((hv_dir / "HELIOS2E_COMPLETE_12JOB_SUMMARY.json").read_text(encoding="utf-8"))
    chi_sum = json.loads((hv_dir / "chi_convergence_summary.json").read_text(encoding="utf-8"))
    vgsqd110 = json.loads((hv_dir / "m4_vgsqd_1p10_part_a.json").read_text(encoding="utf-8"))
    mixed = json.loads((hv_dir / "m4_mixed_estimator_1p10_1p50.json").read_text(encoding="utf-8"))

    # 1. Verify all 6 manifest artifact SHA-256s
    sha_checks = {}
    all_artifact_shas_ok = True
    for k, v in cert["artifacts"].items():
        if isinstance(v, dict) and "path" in v and "sha256" in v:
            p = args.worktree / v["path"]
            actual = sha256_file(p)
            ok = (actual == v["sha256"])
            if not ok:
                all_artifact_shas_ok = False
            sha_checks[k] = {"match": ok, "sha256": actual}

    # 2. Audit all 8 Helios-2SC syntax receipts + 12 Helios-2E receipts
    config_checks = []
    real_qpu_hits = 0

    syntax_files = sorted((hv_dir / "syntax").glob("*.json"))
    for sf in syntax_files:
        sd = json.loads(sf.read_text(encoding="utf-8"))
        ca = audit_helios.audit_helios_config(sd["backend_config"])
        if not ca["checks"].get("zero_real_qpu_submissions", False):
            real_qpu_hits += 1
        defects = list(ca["defects"])
        if sd.get("qpu_submitted") is not False:
            defects.append("qpu_submitted != False")
        if sd.get("job_status") != "JobStatusEnum.COMPLETED":
            defects.append(f"job_status={sd.get('job_status')}")
        config_checks.append({
            "label": sd["name"],
            "kind": "Helios-2SC",
            "job_id": sd["execute_job_id"],
            "status": "PASS" if not defects else "FAIL",
            "defects": defects,
        })

    total_hqc = 0.0
    total_shots_req = 0
    total_shots_valid = 0
    missing_backend_config_keys = []
    npz_stats = {}
    all_npz_ok = True

    for jmeta in summary12["jobs"]:
        grp = jmeta["group"]
        name = jmeta["name"]
        rec_path = hv_dir / grp / f"{name}_receipt.json"
        rd = json.loads(rec_path.read_text(encoding="utf-8"))
        req = int(rd["n_shots_requested"])
        tot = int(rd["shot_stats"]["total_shots"])
        val = int(rd["shot_stats"]["valid_shots"])
        hqc = float(rd["job_cost_hqc"])
        total_hqc += hqc
        total_shots_req += req
        total_shots_valid += val

        defects = []
        if rd.get("qpu_submitted") is not False:
            defects.append("qpu_submitted != False")
        if rd.get("system_name") != "Helios-2E":
            defects.append(f"system_name={rd.get('system_name')} != Helios-2E")
        if rd.get("job_status") != "JobStatusEnum.COMPLETED":
            defects.append(f"job_status={rd.get('job_status')}")
        if tot != req:
            defects.append(f"shots parsed {tot} != requested {req}")
        if rd["execute_job_id"] != jmeta["execute_job_id"]:
            defects.append("job_id mismatch vs summary")

        cfg = rd.get("backend_config")
        if cfg is None:
            missing_backend_config_keys.append(name)
        else:
            ca = audit_helios.audit_helios_config({"backend_config": cfg, "n_shots_requested": req, "n_shots_received": tot})
            if not ca["checks"].get("zero_real_qpu_submissions", False):
                real_qpu_hits += 1
            defects.extend(ca["defects"])
            sim = cfg["emulator_config"]["simulator"]
            em = cfg["emulator_config"]["error_model"]
            if sim.get("precision") != 64 or sim.get("chi") != int(rd["mps_chi"]) or sim.get("seed") is not None:
                defects.append(f"simulator mismatch {sim}")
            expected_em = "QSystemErrorModel" if rd["noisy_simulation"] else "NoErrorModel"
            if em.get("type") != expected_em:
                defects.append(f"error_model={em.get('type')} != {expected_em}")
            if rd["noisy_simulation"] and em.get("name") != "alpha":
                defects.append(f"error_model.name={em.get('name')} != alpha")

        config_checks.append({
            "label": name,
            "kind": "Helios-2E",
            "chi": int(rd["mps_chi"]),
            "noisy": bool(rd["noisy_simulation"]),
            "cost_hqc": hqc,
            "shots_req": req,
            "shots_valid": val,
            "has_backend_config_dump": cfg is not None,
            "status": "PASS" if not defects else "FAIL",
            "defects": defects,
        })

        # 3. Independently hash & decode raw 56-bit samples.npz
        npz_path = hv_dir / jmeta["samples_npz"]
        actual_sha = sha256_file(npz_path)
        st = analyze_n2_npz(npz_path)
        npz_ok = (
            actual_sha == jmeta["samples_sha256"] == rd["samples_sha256"]
            and st["sector_ok"]
            and st["n_shots_req"] == req
            and st["n_valid"] == val == jmeta["n_valid_shots"]
            and st["distinct_dets"] == jmeta["distinct_dets"]
            and st["distinct_half_strings"] == jmeta["distinct_half_strings"]
        )
        if not npz_ok:
            all_npz_ok = False
        npz_stats[name] = {
            "sha256_match": actual_sha == jmeta["samples_sha256"],
            "sector_ok": st["sector_ok"],
            "n_valid": st["n_valid"],
            "distinct_dets": st["distinct_dets"],
            "distinct_half_strings": st["distinct_half_strings"],
            "status": "PASS" if npz_ok else "FAIL",
            "_raw": st,
        }

    # Recompute chi-ladder metrics vs chi=128 directly from raw .npz shots
    ref_st = npz_stats["n2_2-00_qre_chi128_noiseless"]["_raw"]
    ref_probs = {k: v / ref_st["n_valid"] for k, v in ref_st["det_counts"].items()}
    ref_support = set(ref_probs.keys())
    ref_marg = ref_st["occ_marginals"]
    chi_checks = {}
    all_chi_ok = True
    for r in chi_sum["runs"]:
        name = r["name"]
        st = npz_stats[name]["_raw"]
        probs = {k: v / st["n_valid"] for k, v in st["det_counts"].items()}
        all_keys = set(probs.keys()) | ref_support
        tvd = 0.5 * sum(abs(probs.get(k, 0.0) - ref_probs.get(k, 0.0)) for k in all_keys)
        marg_max = float(np.max(np.abs(st["occ_marginals"] - ref_marg)))
        mass_in_ref = sum(v for k, v in probs.items() if k in ref_support)
        ok = (
            abs(tvd - r["tvd_vs_ref"]) < 5e-4
            and abs(marg_max - r["marginal_max_abs_diff"]) < 5e-4
            and abs(mass_in_ref - r["prob_mass_in_ref_support"]) < 5e-4
        )
        if not ok:
            all_chi_ok = False
        chi_checks[name] = {
            "tvd_recomputed": round(tvd, 4),
            "tvd_recorded": r["tvd_vs_ref"],
            "marg_max_recomputed": round(marg_max, 5),
            "marg_max_recorded": r["marginal_max_abs_diff"],
            "mass_in_ref_recomputed": round(mass_in_ref, 4),
            "mass_in_ref_recorded": r["prob_mass_in_ref_support"],
            "status": "PASS" if ok else "FAIL",
        }

    # Recompute VGSQD cross-geometry unions directly from the 8 anchor .npz files
    qre_union: set[int] = set()
    lucj_union: set[int] = set()
    for tag in ["1-10", "1-50", "2-00", "3-00"]:
        qre_union |= npz_stats[f"n2_qre_r0_{tag}"]["_raw"]["half_strings"]
        lucj_union |= npz_stats[f"n2_lucj_r0_{tag}"]["_raw"]["half_strings"]
    overlap = len(qre_union & lucj_union)
    vgsqd_pool_ok = (
        len(qre_union) == summary12["vgsqd_pool_stats"]["qre_pooled_union_half_strings"] == 26
        and len(lucj_union) == summary12["vgsqd_pool_stats"]["lucj_pooled_union_half_strings"] == 17
        and overlap == summary12["vgsqd_pool_stats"]["qre_vs_lucj_overlap"] == 17
    )

    for v in npz_stats.values():
        v.pop("_raw", None)

    # 4. Audit 1.10A VGSQD attribution & 36-point Mixed Estimator (checking ambient_gs_eh overshoot!)
    g110 = vgsqd110["geometries"]["1.10A"]
    arms = g110["arms"]
    vgsqd_max_s2 = 0.0
    vgsqd_max_res = 0.0
    vgsqd_gates_ok = True
    for a in arms.values():
        for rec in [a["raw_seed_eval"]] + a["steps"]:
            vgsqd_max_s2 = max(vgsqd_max_s2, abs(rec["s2"]))
            vgsqd_max_res = max(vgsqd_max_res, abs(rec["physical_residual_eh"]))
            if not rec["passed_gates_4_5"]:
                vgsqd_gates_ok = False
    xq_k2500_ueh = (arms["classical_control"]["steps"][-1]["energy_eh"] - arms["vgsqd_pooled_qre"]["steps"][-1]["energy_eh"]) * 1e6

    n_mixed_pts = 0
    n_overshoot_fci = 0
    n_overshoot_ambient = 0
    ambient_overshoot_examples = []
    for geom, gdata in mixed["geometries"].items():
        hci_ref = gdata["qat_refs"]["hci"]
        for basis in ("d2h_no", "d2h_coo"):
            bdata = gdata[basis]
            amb_gs = bdata["ambient_gs_eh"]
            for p in bdata["points"]:
                n_mixed_pts += 1
                emix = p["e_mix_phase_aligned_eh"]
                if emix < hci_ref:
                    n_overshoot_fci += 1
                if emix < amb_gs:
                    n_overshoot_ambient += 1
                    if p["ref_K"] == 200 and p["t"] == 0.8:
                        ambient_overshoot_examples.append({
                            "geom": geom,
                            "basis": basis,
                            "ref_dim": p["ref_dim"],
                            "e_mix_eh": round(emix, 6),
                            "ambient_gs_eh": round(amb_gs, 6),
                            "overshoot_below_ambient_gs_meh": round((amb_gs - emix) * 1000.0, 2),
                        })

    hqc_match = abs(total_hqc - float(summary12["total_hqc"])) < 1e-6 and abs(total_hqc - 949.28) < 1e-6
    shots_match = (total_shots_req == 1600 and total_shots_valid == 1584)
    all_configs_ok = (len(syntax_files) == 8) and all(c["status"] == "PASS" for c in config_checks) and real_qpu_hits == 0 and hqc_match and shots_match

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_n2_m4_part_a.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "worktree": str(args.worktree),
        "artifact_sha256_checks": sha_checks,
        "gate_6_and_8_nexus": {
            "all_configs_passed": all_configs_ok,
            "n_syntax_receipts": len(syntax_files),
            "n_helios2e_receipts": len(summary12["jobs"]),
            "real_qpu_submissions": real_qpu_hits,
            "total_hqc": round(total_hqc, 4),
            "hqc_match": hqc_match,
            "total_shots_requested": total_shots_req,
            "total_shots_valid": total_shots_valid,
            "shots_match": shots_match,
            "missing_backend_config_keys": missing_backend_config_keys,
            "config_checks": config_checks,
        },
        "raw_56q_shot_recomputation": {
            "n_npz_verified": len(npz_stats),
            "all_npz_passed": all_npz_ok,
            "all_chi_passed": all_chi_ok,
            "vgsqd_pool_passed": vgsqd_pool_ok,
            "qre_union_size": len(qre_union),
            "lucj_union_size": len(lucj_union),
            "qre_lucj_overlap": overlap,
            "chi_checks": chi_checks,
            "npz_stats": npz_stats,
        },
        "vgsqd_1p10_audit": {
            "lane": vgsqd110["lane"],
            "verified_lane": g110["verified_lane"],
            "all_gates_4_5_passed": vgsqd_gates_ok,
            "max_abs_s2": vgsqd_max_s2,
            "max_physical_residual_eh": vgsqd_max_res,
            "xq_k2500_ueh": round(xq_k2500_ueh, 4),
        },
        "mixed_estimator_audit": {
            "n_points_checked": n_mixed_pts,
            "n_overshoot_below_fci": n_overshoot_fci,
            "n_overshoot_below_ambient_gs": n_overshoot_ambient,
            "ambient_overshoot_at_refK200_t0p8": ambient_overshoot_examples,
        },
        "part_a_all_passed": bool(
            all_artifact_shas_ok
            and all_configs_ok
            and all_npz_ok
            and all_chi_ok
            and vgsqd_pool_ok
            and vgsqd_gates_ok
            and vgsqd110["lane"] == "deployable"
            and cert["real_qpu_submissions"] == 0
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "part_a_all_passed": out["part_a_all_passed"],
        "all_artifact_shas_ok": all_artifact_shas_ok,
        "n_configs_audited": len(config_checks),
        "real_qpu_submissions": real_qpu_hits,
        "total_hqc": round(total_hqc, 4),
        "total_shots": f"{total_shots_valid}/{total_shots_req}",
        "all_npz_passed": all_npz_ok,
        "all_chi_passed": all_chi_ok,
        "vgsqd_pool_passed": vgsqd_pool_ok,
        "vgsqd_max_s2": vgsqd_max_s2,
        "vgsqd_max_res": vgsqd_max_res,
        "xq_k2500_ueh": round(xq_k2500_ueh, 4),
        "mixed_estimator_audit": out["mixed_estimator_audit"],
    }, indent=2))
    return 0 if out["part_a_all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
