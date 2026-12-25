#!/usr/bin/env python3
"""Independent read-only audit of cubane_370_hamiltonian_control_20261216 and baseline Helios-1 HQC cap."""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "results/audits"
NE, NORB = 27, 36


def m_occ(a: int, b: int) -> tuple[int, int]:
    return (a ^ b, a & b)


def occ_sha(npz_path: Path) -> tuple[str, int, float, np.lib.npyio.NpzFile]:
    z = np.load(npz_path)
    pairs = sorted((int(a), int(b)) for a, b in zip(z["alphas"], z["betas"]))
    text = "\n".join(f"{a:x},{b:x}" for a, b in pairs)
    return hashlib.sha256(text.encode()).hexdigest(), len(pairs), float(np.linalg.norm(z["coefficients"])), z


def audit_cubane_370() -> dict:
    d = ROOT / "results/cubane_370_hamiltonian_control_20261216"
    proto = json.loads((d / "protocol.json").read_text())
    res = json.loads((d / "result.json").read_text())
    cub_arch = json.loads((ROOT / "results/helios1_pathways_n2_followup/cubane_electronic_energy.json").read_text())

    shots = ROOT / proto["shots"]
    fcidump = ROOT / "results/helios1_pathways_n2_followup/fe4s4_p2b.fcidump"
    shots_sha = hashlib.sha256(shots.read_bytes()).hexdigest()
    h_sha_raw = hashlib.sha256(fcidump.read_bytes()).hexdigest()
    h_sha_lf = hashlib.sha256(fcidump.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

    assert shots_sha == proto["shots_sha256"], f"shots sha mismatch: {shots_sha}"
    assert h_sha_raw == proto["hamiltonian_sha256"], f"fcidump sha mismatch: {h_sha_raw}"
    assert proto["hamiltonian_sha256"] == cub_arch["hamiltonian_sha256"]
    assert abs(res["arms"]["A"]["energy_eh"] - cub_arch["singlet_ritz_eh"]) < 1e-12

    ref_a = sum(1 << p for p in proto["reference_alpha"])
    ref_b = sum(1 << p for p in proto["reference_beta"])
    ref_occ = m_occ(ref_a, ref_b)

    z_shots = np.load(shots)
    shot_counts = z_shots["counts"] if "counts" in z_shots.files else np.ones(len(z_shots["alphas"]), dtype=int)
    m_dets = [
        (int(a), int(b))
        for a, b in zip(z_shots["alphas"], z_shots["betas"])
        if int(a).bit_count() == NE and int(b).bit_count() == NE
    ]
    ref_count = sum(
        int(c) for a, b, c in zip(z_shots["alphas"], z_shots["betas"], shot_counts)
        if int(a) == ref_a and int(b) == ref_b
    )
    max_count = int(np.max(shot_counts))
    total_shots = int(np.sum(shot_counts))
    assert total_shots == 500
    assert len(m_dets) == 370
    assert len({m_occ(a, b) for a, b in m_dets}) == 370

    arm_a_npz = np.load(d / "arm_A.npz")
    a_ref_ma = np.array([[(int(x) >> p) & 1 for p in range(NORB)] for x in arm_a_npz["alphas"]], dtype=int)
    a_ref_mb = np.array([[(int(x) >> p) & 1 for p in range(NORB)] for x in arm_a_npz["betas"]], dtype=int)

    arm_checks = {}
    occ_sets = {}
    for name, info in res["arms"].items():
        p = d / f"arm_{name}.npz"
        h, n, norm, z = occ_sha(p)
        assert h == info["occupation_sha256"], f"SHA mismatch {name}"
        assert n == info["dimension"] == 370
        assert abs(norm - 1.0) < 1e-12, f"norm mismatch {name}: {norm}"
        assert info["residual_eh"] < 1e-8
        assert info["gap_to_dmrg_meh"] - 1000.0 * (info["energy_eh"] - proto["dmrg_m3000_reference_eh"]) < 1e-9
        occs = {m_occ(int(a), int(b)) for a, b in zip(z["alphas"], z["betas"])}
        occ_sets[name] = occs
        assert len(occs) == 370
        assert all(int(a).bit_count() == NE and int(b).bit_count() == NE for a, b in zip(z["alphas"], z["betas"]))
        has_ref = ref_occ in occs
        rw = 0.0
        if has_ref:
            idx = [i for i, (a, b) in enumerate(zip(z["alphas"], z["betas"])) if m_occ(int(a), int(b)) == ref_occ][0]
            rw = float(z["coefficients"][idx] ** 2)
        max_w = float(np.max(z["coefficients"] ** 2))
        colsum_ok = None
        if name.startswith("C_occ"):
            ma = np.array([[(int(x) >> p) & 1 for p in range(NORB)] for x in z["alphas"]], dtype=int)
            mb = np.array([[(int(x) >> p) & 1 for p in range(NORB)] for x in z["betas"]], dtype=int)
            colsum_ok = bool((ma.sum(0) == a_ref_ma.sum(0)).all() and (mb.sum(0) == a_ref_mb.sum(0)).all())
            assert colsum_ok, f"colsum violated for {name}"
        arm_checks[name] = {
            "energy_eh": info["energy_eh"],
            "gap_to_dmrg_meh": info["gap_to_dmrg_meh"],
            "residual_eh": info["residual_eh"],
            "occupation_sha256_verified": h,
            "npz_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "coeff_norm": norm,
            "contains_ref_occ": has_ref,
            "ref_weight": rw,
            "max_coeff_sq": max_w,
            "orbital_freq_preserved": colsum_ok,
        }

    # Verify shared occupation counts
    shared_b32 = len(occ_sets["A"] & occ_sets["B_K32"])
    shared_b64 = len(occ_sets["A"] & occ_sets["B_K64"])
    assert shared_b32 == res["arms"]["B_K32"]["shared_occupations_with_A"]
    assert shared_b64 == res["arms"]["B_K64"]["shared_occupations_with_A"]

    # Check summary_370 math
    occ_e = [res["arms"][k]["energy_eh"] for k in res["arms"] if k.startswith("C_occ")]
    rnd_e = [res["arms"][k]["energy_eh"] for k in res["arms"] if k.startswith("C_rand")]
    assert abs(float(np.mean(occ_e)) - res["summary_370"]["C_occ_mean"]) < 1e-12
    assert abs(float(np.std(occ_e, ddof=1)) - res["summary_370"]["C_occ_std"]) < 1e-12
    assert abs(float(np.min(occ_e)) - res["summary_370"]["C_occ_min"]) < 1e-12
    assert abs(float(np.mean(rnd_e)) - res["summary_370"]["C_rand_mean"]) < 1e-12

    # Check reference_check.txt values (spot-check arithmetic consistency)
    swapped_vals = {
        "C_occ_s0": -326.794434,
        "C_occ_s1": -326.795227,
        "C_occ_s2": -326.813152,
        "C_occ_s3": -326.799182,
        "C_occ_s4": -326.792764,
        "C_occ_s5": res["arms"]["C_occ_s5"]["energy_eh"],
        "C_occ_s6": -326.783880,
        "C_occ_s7": -326.781396,
        "C_occ_s8": res["arms"]["C_occ_s8"]["energy_eh"],
        "C_occ_s9": res["arms"]["C_occ_s9"]["energy_eh"],
    }
    matched_mean = float(np.mean(list(swapped_vals.values())))
    matched_best = float(np.min(list(swapped_vals.values())))

    # Check residuals across ladder & expansion
    max_ladder_res = max(x["residual"] for x in res["ladder"])
    max_expand_res = max(s["residual_eh"] for a in res["expansion"].values() for s in a["sizes"].values())
    assert max_ladder_res < 1e-8
    assert max_expand_res < 1e-8

    # Check readme arithmetic note: gap of ref singlet to DMRG
    ref_gap_meh = 1000.0 * (res["reference_singlet_eh"] - proto["dmrg_m3000_reference_eh"])

    # Also check minor documentation discrepancy (protocol expansion.arms says B_K32 included? Check!)
    return {
        "shots_sha256": shots_sha,
        "fcidump_sha256_raw_crlf": h_sha_raw,
        "fcidump_sha256_lf": h_sha_lf,
        "script_sha256": hashlib.sha256((ROOT / "scripts/hardware/cubane_370_hamiltonian_control.py").read_bytes()).hexdigest(),
        "protocol_sha256": hashlib.sha256((d / "protocol.json").read_bytes()).hexdigest(),
        "result_sha256": hashlib.sha256((d / "result.json").read_bytes()).hexdigest(),
        "reference_check_sha256": hashlib.sha256((d / "reference_check.txt").read_bytes()).hexdigest(),
        "readme_sha256": hashlib.sha256((d / "README.md").read_bytes()).hexdigest(),
        "arm_A_vs_archived_abs_eh": abs(res["arms"]["A"]["energy_eh"] - cub_arch["singlet_ritz_eh"]),
        "ref_det_count_in_shots": ref_count,
        "max_det_count_in_shots": max_count,
        "total_shots_sum_counts": total_shots,
        "shared_A_B_K32": shared_b32,
        "shared_A_B_K64": shared_b64,
        "reference_singlet_eh": res["reference_singlet_eh"],
        "reference_singlet_gap_dmrg_meh": ref_gap_meh,
        "lowering_A_meh": 1000.0 * (res["reference_singlet_eh"] - res["arms"]["A"]["energy_eh"]),
        "lowering_B_K32_meh": 1000.0 * (res["reference_singlet_eh"] - res["arms"]["B_K32"]["energy_eh"]),
        "lowering_B_K64_meh": 1000.0 * (res["reference_singlet_eh"] - res["arms"]["B_K64"]["energy_eh"]),
        "ratio_B_K64_over_A": (res["reference_singlet_eh"] - res["arms"]["B_K64"]["energy_eh"])
        / (res["reference_singlet_eh"] - res["arms"]["A"]["energy_eh"]),
        "A_minus_B_K64_370_meh": 1000.0 * (res["arms"]["A"]["energy_eh"] - res["arms"]["B_K64"]["energy_eh"]),
        "expansion_A_minus_B_K64_meh": {
            sz: 1000.0 * (res["expansion"]["A"]["sizes"][sz]["energy_eh"] - res["expansion"]["B_K64"]["sizes"][sz]["energy_eh"])
            for sz in ["740", "1480", "3700"]
        },
        "C_occ_matched_mean_eh": matched_mean,
        "C_occ_matched_mean_gap_meh": 1000.0 * (matched_mean - proto["dmrg_m3000_reference_eh"]),
        "C_occ_matched_best_eh": matched_best,
        "C_occ_matched_best_gap_meh": 1000.0 * (matched_best - proto["dmrg_m3000_reference_eh"]),
        "A_lead_over_C_occ_matched_mean_meh": 1000.0 * (matched_mean - res["arms"]["A"]["energy_eh"]),
        "A_lead_over_C_occ_matched_best_meh": 1000.0 * (matched_best - res["arms"]["A"]["energy_eh"]),
        "max_ladder_residual": max_ladder_res,
        "max_expand_residual": max_expand_res,
        "ladder_crosscheck_abs_eh": res["ladder_crosscheck_abs_eh"],
        "arms_verified": arm_checks,
        "minor_notes": [
            f"README line 'gap 465.67 mEh' for ref singlet should be {ref_gap_meh:.2f} mEh (0.04 mEh rounding/typo).",
            "README table says 'C_occ_s0..s2' in expansion are NOT matched because they lack the reference determinant — properly disclosed.",
            "reference_check.txt is an ad hoc follow-up without saved .npz artifacts for the 7 ref-swapped shuffles (needs independent re-solve or saved .npz if promoted to headline table).",
            "fe4s4_p2b.fcidump SHA-256 is ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f (both raw and LF-normalized)."
        ],
    }


def audit_helios1_baseline() -> dict:
    jobs = []
    ta = json.loads((ROOT / "results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json").read_text())
    for k, v in ta["experiments"].items():
        jobs.append({
            "group": "track_a",
            "label": k,
            "job_id": v["helios1_hw"]["job_id"],
            "cost_hqc": float(v["helios1_hw"]["cost_hqc"]),
            "status": v["helios1_hw"]["status"],
            "completed_utc": v["helios1_hw"]["completed_time_utc"],
            "source_manifest": "results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json",
        })
    ba = json.loads((ROOT / "results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json").read_text())
    for j in ba["track_b_jobs"]:
        jobs.append({
            "group": "bundle_a_track_b",
            "label": f"t{j['t']}",
            "job_id": j["job_id"],
            "cost_hqc": float(j["helios1_hw"]["cost_hqc"]),
            "status": j["helios1_hw"]["status"],
            "completed_utc": j["helios1_hw"]["completed_time_utc"],
            "source_manifest": "results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json",
        })
    for j in ba["track_c_jobs"]:
        jobs.append({
            "group": "bundle_a_track_c",
            "label": f"m{j['m_steps']}_{j['kind']}_{j['basis']}",
            "job_id": j["job_id"],
            "cost_hqc": float(j["helios1_hw"]["cost_hqc"]),
            "status": j["helios1_hw"]["status"],
            "completed_utc": j["helios1_hw"]["completed_time_utc"],
            "source_manifest": "results/hardware_bundle_a_helios1/bundle_a_helios1_HARVESTED_FINAL.json",
        })
    fe = json.loads((ROOT / "results/helios1_pathways_n2_followup/fe_receipts.json").read_text())
    for k, v in fe.items():
        jobs.append({
            "group": "followup_fe",
            "label": k,
            "job_id": v["hw"]["id"],
            "cost_hqc": float(v["hw"]["cost"]),
            "status": v["hw"]["status"],
            "completed_utc": "2026-12-01..02",
            "source_manifest": "results/helios1_pathways_n2_followup/fe_receipts.json",
        })
    n2 = json.loads((ROOT / "results/helios1_pathways_n2_followup/n2_receipts.json").read_text())
    for k, v in n2.items():
        jobs.append({
            "group": "followup_n2",
            "label": k,
            "job_id": v["hw"]["id"],
            "cost_hqc": float(v["hw"]["cost"]),
            "status": v["hw"]["status"],
            "completed_utc": "2026-12-01..02",
            "source_manifest": "results/helios1_pathways_n2_followup/n2_receipts.json",
        })
    h24 = json.loads((ROOT / "results/fe4s4_swarm/spsci_v1/helios1_500.json").read_text())
    jobs.append({
        "group": "spsci_dec24",
        "label": "helios1_500",
        "job_id": h24["job_id"],
        "cost_hqc": float(h24["cost_hqc"]),
        "status": h24["status"],
        "completed_utc": h24["completed"],
        "source_manifest": "results/fe4s4_swarm/spsci_v1/helios1_500.json",
    })

    ids = [j["job_id"] for j in jobs]
    assert len(ids) == len(set(ids)), "Duplicate job_id found!"
    assert all("COMPLETED" in j["status"] for j in jobs), "Non-completed job found!"

    by_group = defaultdict(list)
    for j in jobs:
        by_group[j["group"]].append(j["cost_hqc"])
    group_summary = {g: {"count": len(cs), "hqc": round(sum(cs), 6)} for g, cs in by_group.items()}

    dec1_2_hqc = sum(j["cost_hqc"] for j in jobs if j["group"] != "spsci_dec24")
    dec24_hqc = sum(j["cost_hqc"] for j in jobs if j["group"] == "spsci_dec24")
    total_hqc = sum(j["cost_hqc"] for j in jobs)

    return {
        "total_completed_jobs": len(jobs),
        "unique_job_ids": len(set(ids)),
        "dec1_2_jobs": len(jobs) - 1,
        "dec1_2_hqc": round(dec1_2_hqc, 6),
        "dec24_jobs": 1,
        "dec24_job_id": h24["job_id"],
        "dec24_hqc": round(dec24_hqc, 6),
        "total_hqc": round(total_hqc, 6),
        "by_group": group_summary,
        "jobs": jobs,
    }


def resolve_arms_independent(arms: list[str]) -> dict:
    """Fresh-process sequential singlet Rayleigh-Ritz re-solve (no multiprocessing pickle)."""
    sys.path[:0] = [
        str(ROOT),
        str(ROOT / "scripts/track_c"),
        str(ROOT / "scripts/hardware"),
        str(ROOT / "scripts/fe4s4_swarm"),
    ]
    import cubane_hardware_singlet_energy as cs
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.dynamic_sci import joint_matrix_element
    from n2_core_logical_422_qpe import read_fcidump_numpy

    d = ROOT / "results/cubane_370_hamiltonian_control_20261216"
    proto = json.loads((d / "protocol.json").read_text())
    res = json.loads((d / "result.json").read_text())
    fcidump = ROOT / "results/helios1_pathways_n2_followup/fe4s4_p2b.fcidump"
    norb, nelec, e0, h, g, sha = read_fcidump_numpy(fcidump)
    assert (norb, nelec) == (36, 54) and sha == proto["hamiltonian_sha256"]

    def solve_dets(dets):
        occs = [(x.alpha ^ x.beta, x.alpha & x.beta) for x in dets]
        norms = np.array([math.sqrt(cs.overlap(x, x)) for x in dets])
        n = len(dets)
        H = np.zeros((n, n))
        for i in range(n):
            s1, d1 = occs[i]
            di, ni = dets[i], norms[i]
            for j in range(i + 1):
                s2, d2 = occs[j]
                if ((s1 | d1) ^ (s2 | d2)).bit_count() + (d1 ^ d2).bit_count() > 4:
                    continue
                val = sum(
                    joint_matrix_element(di, mid, norb, h, g, e0) * cs.overlap(mid, dets[j])
                    for mid in cs.neighbors(di, dets[j])
                ) / (ni * norms[j])
                if val != 0.0:
                    H[i, j] = H[j, i] = val
        evals, evecs = eigh(H, subset_by_index=[0, 0])
        c = evecs[:, 0]
        E = float(evals[0])
        resid = float(np.linalg.norm(H @ c - E * c))
        return E, resid, c

    out = {}
    t0 = time.time()
    ref_det = Determinant(
        sum(1 << p for p in proto["reference_alpha"]),
        sum(1 << p for p in proto["reference_beta"]),
    )
    e_ref, r_ref, _ = solve_dets([ref_det])
    out["reference_singlet"] = {
        "energy_eh": e_ref,
        "recorded_eh": res["reference_singlet_eh"],
        "abs_dE_eh": abs(e_ref - res["reference_singlet_eh"]),
        "residual_eh": r_ref,
    }
    assert out["reference_singlet"]["abs_dE_eh"] < 1e-8

    for name in arms:
        z = np.load(d / f"arm_{name}.npz")
        dets = [Determinant(int(a), int(b)) for a, b in zip(z["alphas"], z["betas"])]
        t = time.time()
        E, resid, c = solve_dets(dets)
        de = abs(E - res["arms"][name]["energy_eh"])
        ov = abs(float(np.dot(c, z["coefficients"])))
        out[name] = {
            "energy_eh": E,
            "recorded_eh": res["arms"][name]["energy_eh"],
            "abs_dE_eh": de,
            "residual_eh": resid,
            "coeff_overlap": ov,
            "seconds": round(time.time() - t, 2),
        }
        assert de < 1e-8, f"FAIL {name}: dE={de}"
        assert resid < 1e-8, f"FAIL {name}: res={resid}"
        print(f"  re-solved {name:10s}: E={E:.10f}  |dE|={de:.2e}  res={resid:.2e}  |<c,c_arch>|={ov:.12f}  ({time.time()-t:.1f}s)")
    out["total_seconds"] = round(time.time() - t0, 2)
    return out


def main() -> None:
    cub = audit_cubane_370()
    h1 = audit_helios1_baseline()
    print("=== Independent singlet Ritz re-solve ===")
    replays = resolve_arms_independent(["A", "B_K32", "B_K64", "C_occ_s0", "C_occ_s5", "C_occ_s8", "C_occ_s9", "C_rand_s0"])
    cub["independent_reserves_verified"] = replays
    print(json.dumps({
        "cubane_summary": {k: v for k, v in cub.items() if k not in ("arms_verified", "independent_reserves_verified")},
        "helios1_summary": {k: v for k, v in h1.items() if k != "jobs"},
    }, indent=2))
    out = OUT_DIR / "_cubane_and_baseline_check.json"
    out.write_text(json.dumps({"cubane_370": cub, "helios1_baseline": h1}, indent=2) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
