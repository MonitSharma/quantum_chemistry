"""Non-blocking status checker & harvester for all 43 Track C SelenePlus jobs (0 HQC)."""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/track_c"))

from run_track_c_helios1e import decode_4q_energy, parse_qir_labeled_shots  # noqa: E402
from track_c_helios1e_circuits import (  # noqa: E402
    build_422_code,
    build_4q_core_from_path,
    build_iceberg_6q_matched_pair,
    build_iceberg_862_code,
    build_n2_422_matched_pair,
    build_n2_56q_phase_interference_circuit,
    build_n2_6q_triple_bond_core,
    decode_n2_6q_energy_from_shots,
    extract_56q_interference,
    fit_n2_4q_ansatz,
    fit_n2_6q_ansatz,
)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    import qnexus as qnx

    out_dir = ROOT / "results/track_c_helios1e"
    rec_dir = out_dir / "receipts"
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    sc_man = json.loads((out_dir / "track_c_helios1e_manifest.json").read_text(encoding="utf-8"))

    # 1. Harvest any newly completed receipts cleanly (with streaming-consistency retry)
    counts: dict[str, int] = {}
    raw_cache: dict[str, np.ndarray] = {}
    ext_cache: dict[str, dict[str, np.ndarray]] = {}
    rec_map: dict[str, dict] = {}
    for p in sorted(rec_dir.glob("*_SelenePlus.json")):
        rec = json.loads(p.read_text(encoding="utf-8"))
        name = rec["name"]
        raw_gz = raw_dir / f"{name}_SelenePlus.tsv.gz"
        if not (rec.get("status", "").endswith("COMPLETED") and raw_gz.exists()):
            j = qnx.jobs.get(id=rec["job_id"])
            st = qnx.jobs.status(j)
            rec["status"] = str(st.status)
            if "COMPLETED" in rec["status"]:
                rec["completed_utc"] = datetime.now(timezone.utc).isoformat()
                try:
                    rec["cost_hqc"] = float(qnx.jobs.cost(j))
                except Exception:
                    rec["cost_hqc"] = 0.0
                n_sh = int(rec["n_shots"])
                nb_min = max(rec["circuit_stats"]["n_qubits"], rec["circuit_stats"].get("n_bits", rec["circuit_stats"]["n_qubits"]))
                for _ in range(8):
                    raw_txt = qnx.jobs.results(j)[0].download_result().results
                    if raw_txt.count("OUTPUT\t") >= n_sh * nb_min:
                        break
                    time.sleep(3.0)
                with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                    gz.write(raw_txt)
                rec["raw_tsv_gz"] = str(raw_gz.relative_to(ROOT).as_posix())
                rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)
                p.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
            elif any(x in rec["status"] for x in ("ERROR", "FAILED", "CANCELLED")):
                rec["error_detail"] = str(getattr(st, "error_detail", None))
                p.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        st_short = rec.get("status", "UNKNOWN").split(".")[-1]
        counts[st_short] = counts.get(st_short, 0) + 1
        rec_map[name] = rec
        if st_short == "COMPLETED" and raw_gz.exists():
            txt = gzip.open(raw_gz, "rt", encoding="utf-8").read()
            extra = {}
            if name.startswith("mc_m") and "_unflagged_" in name:
                extra = {"syn": 4 if "_m3_" in name else 8}
            elif name.startswith("mc_m") and "_flagged_" in name:
                w = 4 if "_m3_" in name else 8
                extra = {"syn": w, "flg": w}
            nq_data = 8 if (name.startswith("mc_") or "enc422x2" in name or "iceberg862" in name) else (
                4 if "phys4q" in name else (6 if "phys6q" in name else 56)
            )
            arr, earrs, pmeta = parse_qir_labeled_shots(txt, nq_data, expected_shots=int(rec["n_shots"]), primary_reg="c", extra_regs=extra)
            rec["parse_meta"] = pmeta
            raw_cache[name] = arr
            ext_cache[name] = earrs

    print("STATUS:", counts, "total=", len(rec_map), flush=True)

    # 2. Decode every completed suite into track_c_selene_plus_manifest.json
    manifest = {
        "schema": "track-c-selene-plus/1",
        "backend_config_type": "SelenePlusConfig",
        "emulator_name": "SelenePlus (HeliosRuntime + QSystemErrorModel)",
        "real_hardware": False,
        "is_helios1e": False,
        "real_helios1_hqc": 0.0,
        "status_counts": counts,
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "suites": {},
    }

    # Suite A: bond_lengths
    bl_out = {}
    for tag, r_lbl in (("1-50", "1.50A"), ("2-00", "2.00A"), ("3-00", "3.00A")):
        keys = [f"bl_{tag}_{arm}_{b}" for arm in ("phys4q", "enc422x2") for b in "ZXY"]
        if not all(k in raw_cache for k in keys):
            continue
        fp = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
        core = build_4q_core_from_path(fp, [5, 7, 6, 8], 0b1010)
        p_raw = decode_4q_energy(core["pauli_terms"], raw_cache[f"bl_{tag}_phys4q_Z"], raw_cache[f"bl_{tag}_phys4q_X"], raw_cache[f"bl_{tag}_phys4q_Y"], logical_8q=False, n_postselect=False)
        p_n2 = decode_4q_energy(core["pauli_terms"], raw_cache[f"bl_{tag}_phys4q_Z"], raw_cache[f"bl_{tag}_phys4q_X"], raw_cache[f"bl_{tag}_phys4q_Y"], logical_8q=False, n_postselect=True)
        e_raw = decode_4q_energy(core["pauli_terms"], raw_cache[f"bl_{tag}_enc422x2_Z"], raw_cache[f"bl_{tag}_enc422x2_X"], raw_cache[f"bl_{tag}_enc422x2_Y"], logical_8q=True, n_postselect=False)
        e_n2 = decode_4q_energy(core["pauli_terms"], raw_cache[f"bl_{tag}_enc422x2_Z"], raw_cache[f"bl_{tag}_enc422x2_X"], raw_cache[f"bl_{tag}_enc422x2_Y"], logical_8q=True, n_postselect=True)
        for d in (p_raw, p_n2, e_raw, e_n2):
            d["err_meh"] = round((d["energy_eh"] - core["e_fci_eh"]) * 1e3, 3)
        slopes_p = {"Z": 0.082, "X": 0.0888, "Y": 0.0888}
        slopes_e = {"Z": 0.220, "X": 0.2216, "Y": 0.2212}
        bl_q = sc_man.get("suites", {}).get("bond_lengths", {}).get(r_lbl, {}).get("quotes", {})
        if bl_q:
            for b in "ZXY":
                qp, qe = bl_q.get(f"bl_{tag}_phys4q_{b}"), bl_q.get(f"bl_{tag}_enc422x2_{b}")
                if qp: slopes_p[b] = (qp["cost_hqc"] - 5.0) / qp["n_shots"]
                if qe: slopes_e[b] = (qe["cost_hqc"] - 5.0) / qe["n_shots"]
        vh_p = sum(p_n2["var_per_raw_shot_eh2"][b] * slopes_p[b] for b in "ZXY") * 1e6
        vh_e = sum(e_n2["var_per_raw_shot_eh2"][b] * slopes_e[b] for b in "ZXY") * 1e6
        bp, be = abs(p_n2["err_meh"]), abs(e_n2["err_meh"])
        b_star = round(15.0 + (vh_e - vh_p) / (bp ** 2 - be ** 2), 2) if (be < bp and vh_e > vh_p) else None
        bl_out[r_lbl] = dict(
            e_fci_eh=core["e_fci_eh"], corr_meh=core["corr_meh"],
            runs={k: dict(job_id=rec_map[k]["job_id"], cost_hqc=rec_map[k].get("cost_hqc"), parse=rec_map[k]["parse_meta"], raw_sha256=rec_map[k]["raw_tsv_gz_sha256"]) for k in keys},
            analysis=dict(phys4q_raw=p_raw, phys4q_n2_ps=p_n2, enc422x2_stab=e_raw, enc422x2_stab_n2_ps=e_n2, crossover_b_star_n2ps_hqc=b_star),
        )
        print(f"  [Suite A {r_lbl}] phys_N2={p_n2['err_meh']:+.2f} | enc_N2={e_n2['err_meh']:+.2f} | B*={b_star}", flush=True)
    if bl_out:
        manifest["suites"]["bond_lengths"] = bl_out

    # Suite B: mid_circuit
    fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    core2 = build_4q_core_from_path(fp2, [5, 7, 6, 8], 0b1010)
    mc_out = {}
    for m_steps in (3, 6):
        modes_out = {}
        for mode in ("none", "unflagged", "flagged"):
            keys = [f"mc_m{m_steps}_{mode}_{b}" for b in "ZXY"]
            if not all(k in raw_cache for k in keys):
                continue
            eoc = decode_4q_energy(core2["pauli_terms"], raw_cache[keys[0]], raw_cache[keys[1]], raw_cache[keys[2]], logical_8q=True, n_postselect=True)
            eoc["err_meh"] = round((eoc["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
            entry = dict(
                mode=mode,
                runs={k: dict(job_id=rec_map[k]["job_id"], cost_hqc=rec_map[k].get("cost_hqc"), parse=rec_map[k]["parse_meta"], raw_sha256=rec_map[k]["raw_tsv_gz_sha256"]) for k in keys},
                end_of_circuit_only=eoc,
            )
            if mode != "none":
                filt, mc_st = {}, {}
                for b, k in zip("ZXY", keys):
                    arr, earrs = raw_cache[k], ext_cache[k]
                    syn_ok = np.all(earrs["syn"] == 0, axis=1)
                    ok = syn_ok.copy()
                    flg_rej = 0.0
                    if mode == "flagged":
                        flg_ok = np.all(earrs["flg"] == 0, axis=1)
                        flg_rej = float(np.mean(~flg_ok))
                        ok &= flg_ok
                    filt[b] = arr[ok]
                    mc_st[b] = dict(syn_reject_frac=round(float(np.mean(~syn_ok)), 5), flg_reject_frac=round(flg_rej, 5), mid_accept_frac=round(float(np.mean(ok)), 5))
                mid = decode_4q_energy(core2["pauli_terms"], filt["Z"], filt["X"], filt["Y"], logical_8q=True, n_postselect=True)
                mid["err_meh"] = round((mid["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                for b in "ZXY":
                    mid["total_shots"][b] = 1200
                    mid["survival"][b] = round(mid["kept_shots"][b] / 1200, 5)
                entry["with_mid_circuit_ps"] = mid
                entry["mid_circuit_stats"] = mc_st
            modes_out[mode] = entry
        if modes_out:
            mc_out[f"m{m_steps}"] = modes_out
    if mc_out:
        manifest["suites"]["mid_circuit"] = mc_out

    # Suite C: Iceberg [[8,6,2]]
    ice_keys = [f"ice_{arm}_{b}" for arm in ("phys6q", "iceberg862") for b in "ZXY"]
    if all(k in raw_cache for k in ice_keys):
        core6 = build_n2_6q_triple_bond_core(fp2)
        p_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], raw_cache["ice_phys6q_Z"], raw_cache["ice_phys6q_X"], raw_cache["ice_phys6q_Y"], iceberg_8q=False, n_postselect=False)
        p_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], raw_cache["ice_phys6q_Z"], raw_cache["ice_phys6q_X"], raw_cache["ice_phys6q_Y"], iceberg_8q=False, n_postselect=True)
        i_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], raw_cache["ice_iceberg862_Z"], raw_cache["ice_iceberg862_X"], raw_cache["ice_iceberg862_Y"], iceberg_8q=True, n_postselect=False)
        i_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], raw_cache["ice_iceberg862_Z"], raw_cache["ice_iceberg862_X"], raw_cache["ice_iceberg862_Y"], iceberg_8q=True, n_postselect=True)
        for d in (p_raw, p_n3, i_raw, i_n3):
            d["err_meh"] = round((d["energy_eh"] - core6["e_fci_eh"]) * 1e3, 3)
        manifest["suites"]["iceberg"] = dict(
            e_fci_eh=core6["e_fci_eh"], corr_meh=core6["corr_meh"],
            runs={k: dict(job_id=rec_map[k]["job_id"], cost_hqc=rec_map[k].get("cost_hqc"), parse=rec_map[k]["parse_meta"], raw_sha256=rec_map[k]["raw_tsv_gz_sha256"]) for k in ice_keys},
            analysis=dict(phys6q_raw=p_raw, phys6q_n3_ps=p_n3, iceberg862_stab=i_raw, iceberg862_stab_n3_ps=i_n3),
        )
        print(f"  [Suite C Iceberg] phys6q_N3={p_n3['err_meh']:+.2f} | ice_N3={i_n3['err_meh']:+.2f}", flush=True)

    # Suite D: 56q phase interference
    if "n2_56q_im_phase" in raw_cache:
        _, meta56 = build_n2_56q_phase_interference_circuit()
        phys56 = extract_56q_interference(raw_cache["n2_56q_im_phase"], meta56["primary_pair"]["i"], meta56["primary_pair"]["a"], meta56["occ_orbs"], norb=28)
        ideal_val = meta56["exact_ideal_prediction"]["two_im_cross"]
        phys56["ideal_prediction"] = ideal_val
        phys56["z_vs_ideal_sigma"] = round(abs(phys56["cross_est"] - ideal_val) / max(phys56["cross_se"], 1e-12), 3)
        manifest["suites"]["phase_56q"] = dict(
            meta=meta56,
            run=dict(job_id=rec_map["n2_56q_im_phase"]["job_id"], cost_hqc=rec_map["n2_56q_im_phase"].get("cost_hqc"), parse=rec_map["n2_56q_im_phase"]["parse_meta"], raw_sha256=rec_map["n2_56q_im_phase"]["raw_tsv_gz_sha256"]),
            physics=phys56,
        )
        print(f"  [Suite D 56q] 2*Im={phys56['cross_est']:+.4f}+/-{phys56['cross_se']:.4f} (z={phys56['z_vs_zero_sigma']:.2f} sigma)", flush=True)

    out_json = out_dir / "track_c_selene_plus_manifest.json"
    out_json.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote -> {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
