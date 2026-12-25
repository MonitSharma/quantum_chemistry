"""Submit, harvest, and strictly decode Track C Early-FTQC & 56q N2 Suites on Quantinuum SelenePlus.

STRICT LABELING & GUARDRAILS:
  - Uses `qnx.models.SelenePlusConfig` ONLY (`HeliosRuntime + QSystemErrorModel`, 0 real HQC,
    NO `target_region="us"`, NO `Helios-1` or `Helios-1E` submissions!).
  - Every output JSON explicitly sets `backend_config_type: "SelenePlusConfig"`,
    `emulator_name: "SelenePlus (HeliosRuntime + QSystemErrorModel)"`, `real_hardware: false`,
    `is_helios1e: false`, and `real_helios1_hqc: 0.0`.
  - Uses strict QIRResult v2.1 chunk-boundary shot-0 deduplication supporting `RESULT`/`INT` labels.
  - Uses the exact matched X/Y cross-term symmetry estimator for `[[4,2,2]]x2` (matching real Dec 2
    `Helios-1` `n2_equal_hqc_analysis.json`) and exact direct Y readout for Iceberg `[[8,6,2]]`.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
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
    compile_circuit_to_qir_bc,
    decode_n2_6q_energy_from_shots,
    extract_56q_interference,
    fit_n2_4q_ansatz,
    fit_n2_6q_ansatz,
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def submit_or_harvest_selene(
    qnx, project, bc: bytes, stats: dict, name: str, n_shots: int,
    out_dir: Path, *, use_mps: bool = False, chi: int = 64, timeout: int = 3600,
    reuse_receipt: bool = True,
) -> tuple[dict, str]:
    """Run circuit on SelenePlus (HeliosRuntime + QSystemErrorModel, 0 HQC) and archive raw TSV + receipt."""
    from quantinuum_schemas.models import emulator_config as ec

    rec_path = out_dir / "receipts" / f"{name}_SelenePlus.json"
    raw_gz = out_dir / "raw" / f"{name}_SelenePlus.tsv.gz"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    raw_gz.parent.mkdir(parents=True, exist_ok=True)

    qir_sha = sha256_bytes(bc)
    if reuse_receipt and rec_path.exists() and raw_gz.exists():
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        if rec.get("status", "").endswith("COMPLETED") and rec.get("qir_sha256") == qir_sha and rec.get("n_shots") == n_shots:
            print(f"  [CACHED] {name} (SelenePlus) job={rec['job_id']} cost={rec.get('cost_hqc')}", flush=True)
            return rec, gzip.open(raw_gz, "rt", encoding="utf-8").read()

    if use_mps or stats["n_qubits"] > 14:
        sim = ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=int(chi))
        sim_label = f"MatrixProductStateSimulator(precision=64, chi={chi})"
    else:
        sim = ec.StatevectorSimulator()
        sim_label = "StatevectorSimulator()"

    cfg = qnx.models.SelenePlusConfig(
        n_qubits=int(stats["n_qubits"]),
        simulator=sim,
        runtime=ec.HeliosRuntime(),
        error_model=ec.QSystemErrorModel(),
    )
    assert type(cfg).__name__ == "SelenePlusConfig", f"Unexpected backend config: {type(cfg)}"

    tag = f"tc_sp_{name}_{n_shots}_{qir_sha[:8]}"
    job = None
    rec = None
    if rec_path.exists():
        old = json.loads(rec_path.read_text(encoding="utf-8"))
        if old.get("qir_sha256") == qir_sha and old.get("n_shots") == n_shots and old.get("job_id"):
            job = qnx.jobs.get(id=old["job_id"])
            rec = old

    if job is None:
        ref = qnx.qir.upload(qir=bc, name=tag, project=project)
        job = qnx.start_execute_job(
            programs=[ref],
            n_shots=[int(n_shots)],
            n_qubits=[int(stats["n_qubits"])],
            backend_config=cfg,
            name=tag,
            project=project,
        )
        rec = dict(
            name=name,
            backend_config_type="SelenePlusConfig",
            emulator_name="SelenePlus (HeliosRuntime + QSystemErrorModel)",
            simulator=sim_label,
            runtime="HeliosRuntime()",
            error_model="QSystemErrorModel()",
            real_hardware=False,
            is_helios1e=False,
            n_shots=int(n_shots),
            job_id=str(job.id),
            submitted_utc=datetime.now(timezone.utc).isoformat(),
            qir_sha256=qir_sha,
            circuit_stats=stats,
        )
        rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(f"  [SUBMIT] {name} (SelenePlus, n={n_shots}, {sim_label}) job_id={job.id}", flush=True)

    qnx.jobs.wait_for(job, timeout=timeout)
    st = qnx.jobs.status(job)
    rec["status"] = str(st.status)
    rec["completed_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        rec["cost_hqc"] = float(qnx.jobs.cost(job))
    except Exception as exc:
        rec["cost_note"] = f"{type(exc).__name__}: {exc}"[:200]
        rec["cost_hqc"] = 0.0

    raw_txt = ""
    if "COMPLETED" in rec["status"]:
        import time as _time
        for _att in range(8):
            raw_txt = qnx.jobs.results(job)[0].download_result().results
            # Guard against Nexus eventual-consistency streaming right as COMPLETED fires
            if raw_txt.count("OUTPUT\t") >= n_shots * max(stats["n_qubits"], stats.get("n_bits", stats["n_qubits"])):
                break
            _time.sleep(3.0)
        with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
            gz.write(raw_txt)
        rec["raw_tsv_gz"] = str(raw_gz.relative_to(ROOT).as_posix()) if raw_gz.is_relative_to(ROOT) else str(raw_gz)
        rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)
    else:
        rec["error_detail"] = str(getattr(st, "error_detail", None))
    rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(f"  [DONE]   {name} (SelenePlus) status={rec['status']} cost={rec.get('cost_hqc')} HQC", flush=True)
    if "COMPLETED" not in rec["status"]:
        raise RuntimeError(f"SelenePlus job {name} failed: {rec['status']} {rec.get('error_detail')}")
    return rec, raw_txt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=["bond_lengths", "mid_circuit", "iceberg", "phase_56q", "all"], default="all")
    ap.add_argument("--project", default="qat-n2-track-c-helios1e")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results/track_c_helios1e")
    ap.add_argument("--shots-phys", type=int, default=2400)
    ap.add_argument("--shots-enc", type=int, default=1200)
    ap.add_argument("--shots-iceberg", type=int, default=1200)
    ap.add_argument("--shots-56q", type=int, default=500)
    ap.add_argument("--chi", type=int, default=64)
    args = ap.parse_args()

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "circuits").mkdir(exist_ok=True)

    import qnexus as qnx
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    print(f"[Track C SelenePlus] project={args.project} domain={qnx.config.CONFIG.domain} suite={args.suite}", flush=True)

    # Load Helios-1SC quote manifest for exact equal-HQC pricing!
    sc_path = out_dir / "track_c_helios1e_manifest.json"
    sc_man = json.loads(sc_path.read_text(encoding="utf-8")) if sc_path.exists() else {}

    V4, _, _ = build_422_code()
    V_ice, _, _ = build_iceberg_862_code()
    sp_path = out_dir / "track_c_selene_plus_manifest.json"
    sp = json.loads(sp_path.read_text(encoding="utf-8")) if sp_path.exists() else {
        "schema": "track-c-selene-plus/1",
        "backend_config_type": "SelenePlusConfig",
        "emulator_name": "SelenePlus (HeliosRuntime + QSystemErrorModel)",
        "real_hardware": False,
        "is_helios1e": False,
        "real_helios1_hqc": 0.0,
        "suites": {},
    }

    suites = ["bond_lengths", "mid_circuit", "iceberg", "phase_56q"] if args.suite == "all" else [args.suite]

    if "bond_lengths" in suites:
        print("\n=== [SelenePlus] Suite A: [[4,2,2]]x2 Equal-HQC (R = 1.50, 2.00, 3.00 A) ===", flush=True)
        bl_res = {}
        for tag, r_lbl in (("1-50", "1.50A"), ("2-00", "2.00A"), ("3-00", "3.00A")):
            fp = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
            core = build_4q_core_from_path(fp, [5, 7, 6, 8], 0b1010)
            params, fit_err = fit_n2_4q_ansatz(core)
            rec_r = dict(
                geometry=r_lbl, fcidump_sha256=core["fcidump_sha256"],
                e_hf_eh=core["e_hf_eh"], e_fci_eh=core["e_fci_eh"], corr_meh=core["corr_meh"],
                hf_overlap_sq=core["hf_overlap_sq"], fit_err_meh=round(fit_err, 5), runs={},
            )
            arrays = {}
            for basis in ("Z", "X", "Y"):
                c4, c8, _ = build_n2_422_matched_pair(core, V4, params, n_trotter_steps=3, basis=basis, mid_circuit_mode="none")
                for arm, circ, nsh in (("phys4q", c4, args.shots_phys), ("enc422x2", c8, args.shots_enc)):
                    jname = f"bl_{tag}_{arm}_{basis}"
                    bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
                    e_rec, raw = submit_or_harvest_selene(qnx, project, bc, stats, jname, nsh, out_dir)
                    arr, _, pmeta = parse_qir_labeled_shots(raw, stats["n_qubits"], expected_shots=nsh)
                    arrays[(arm, basis)] = arr
                    rec_r["runs"][jname] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
            e_fci = core["e_fci_eh"]
            p_raw = decode_4q_energy(core["pauli_terms"], arrays[("phys4q", "Z")], arrays[("phys4q", "X")], arrays[("phys4q", "Y")], logical_8q=False, n_postselect=False)
            p_n2 = decode_4q_energy(core["pauli_terms"], arrays[("phys4q", "Z")], arrays[("phys4q", "X")], arrays[("phys4q", "Y")], logical_8q=False, n_postselect=True)
            e_raw = decode_4q_energy(core["pauli_terms"], arrays[("enc422x2", "Z")], arrays[("enc422x2", "X")], arrays[("enc422x2", "Y")], logical_8q=True, n_postselect=False)
            e_n2 = decode_4q_energy(core["pauli_terms"], arrays[("enc422x2", "Z")], arrays[("enc422x2", "X")], arrays[("enc422x2", "Y")], logical_8q=True, n_postselect=True)
            for d in (p_raw, p_n2, e_raw, e_n2):
                d["err_meh"] = round((d["energy_eh"] - e_fci) * 1e3, 3)
            # HQC slopes from Helios-1SC manifest (or Dec 2 verified pricing for 2.00A)
            slopes_p = {"Z": 0.082, "X": 0.0888, "Y": 0.0888}
            slopes_e = {"Z": 0.220, "X": 0.2216, "Y": 0.2212}
            bl_q = sc_man.get("suites", {}).get("bond_lengths", {}).get(r_lbl, {}).get("quotes", {})
            if bl_q:
                for b in "ZXY":
                    qp = bl_q.get(f"bl_{tag}_phys4q_{b}")
                    qe = bl_q.get(f"bl_{tag}_enc422x2_{b}")
                    if qp and qp.get("cost_hqc"):
                        slopes_p[b] = (qp["cost_hqc"] - 5.0) / qp["n_shots"]
                    if qe and qe.get("cost_hqc"):
                        slopes_e[b] = (qe["cost_hqc"] - 5.0) / qe["n_shots"]
            vh_p = sum(p_n2["var_per_raw_shot_eh2"][b] * slopes_p[b] for b in "ZXY") * 1e6
            vh_e = sum(e_n2["var_per_raw_shot_eh2"][b] * slopes_e[b] for b in "ZXY") * 1e6
            bp, be = abs(p_n2["err_meh"]), abs(e_n2["err_meh"])
            b_star = round(15.0 + (vh_e - vh_p) / (bp ** 2 - be ** 2), 2) if (be < bp and vh_e > vh_p) else None
            # Also raw-vs-stab B*
            vh_p0 = sum(p_raw["var_per_raw_shot_eh2"][b] * slopes_p[b] for b in "ZXY") * 1e6
            vh_e0 = sum(e_raw["var_per_raw_shot_eh2"][b] * slopes_e[b] for b in "ZXY") * 1e6
            bp0, be0 = abs(p_raw["err_meh"]), abs(e_raw["err_meh"])
            b_star_raw = round(15.0 + (vh_e0 - vh_p0) / (bp0 ** 2 - be0 ** 2), 2) if (be0 < bp0 and vh_e0 > vh_p0) else None
            rec_r["analysis"] = dict(
                phys4q_raw=p_raw, phys4q_n2_ps=p_n2, enc422x2_stab=e_raw, enc422x2_stab_n2_ps=e_n2,
                hqc_slope_per_shot=dict(phys=slopes_p, enc=slopes_e),
                var_hqc_product_meh2_hqc=dict(phys_raw=round(vh_p0, 2), enc_stab=round(vh_e0, 2), phys_n2_ps=round(vh_p, 2), enc_n2_ps=round(vh_e, 2)),
                crossover_b_star_raw_vs_stab_hqc=b_star_raw,
                crossover_b_star_n2ps_hqc=b_star,
            )
            print(f"  [{r_lbl}] phys_N2={p_n2['err_meh']:+.2f}+/-{p_n2['energy_se_eh']*1e3:.2f} | enc_N2={e_n2['err_meh']:+.2f}+/-{e_n2['energy_se_eh']*1e3:.2f} | surv={e_n2['survival']} | B*_raw={b_star_raw} | B*_N2={b_star}", flush=True)
            bl_res[r_lbl] = rec_r
        sp["suites"]["bond_lengths"] = bl_res

    if "mid_circuit" in suites:
        print("\n=== [SelenePlus] Suite B: Mid-Circuit Flagged Syndrome Checks (R = 2.00 A, m = 3, 6) ===", flush=True)
        fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
        core2 = build_4q_core_from_path(fp2, [5, 7, 6, 8], 0b1010)
        params2, _ = fit_n2_4q_ansatz(core2)
        mc_res = dict(geometry="2.00A", e_fci_eh=core2["e_fci_eh"], depths={})
        for m_steps in (3, 6):
            d_rec = dict(n_trotter_steps=m_steps, modes={})
            nsh = args.shots_enc
            for mode in ("none", "unflagged", "flagged"):
                m_entry = dict(mode=mode, runs={})
                arrays = {}
                for basis in ("Z", "X", "Y"):
                    _, c8, meta = build_n2_422_matched_pair(core2, V4, params2, n_trotter_steps=m_steps, basis=basis, mid_circuit_mode=mode)
                    jname = f"mc_m{m_steps}_{mode}_{basis}"
                    bc, stats = compile_circuit_to_qir_bc(c8, name=jname, allow_mid_circuit=(mode != "none"))
                    e_rec, raw = submit_or_harvest_selene(qnx, project, bc, stats, jname, nsh, out_dir)
                    extra_r = {"syn": meta["n_syn_bits"]} if mode == "unflagged" else ({"syn": meta["n_syn_bits"], "flg": meta["n_flg_bits"]} if mode == "flagged" else {})
                    arr, earrs, pmeta = parse_qir_labeled_shots(raw, 8, expected_shots=nsh, primary_reg="c", extra_regs=extra_r)
                    arrays[basis] = (arr, earrs)
                    m_entry["runs"][basis] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
                eoc = decode_4q_energy(core2["pauli_terms"], arrays["Z"][0], arrays["X"][0], arrays["Y"][0], logical_8q=True, n_postselect=True)
                eoc["err_meh"] = round((eoc["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                m_entry["end_of_circuit_only"] = eoc
                if mode != "none":
                    filt = {}
                    mc_stats = {}
                    for basis in ("Z", "X", "Y"):
                        arr, earrs = arrays[basis]
                        syn_ok = np.all(earrs["syn"] == 0, axis=1)
                        ok = syn_ok.copy()
                        flg_rej = 0.0
                        if mode == "flagged":
                            flg_ok = np.all(earrs["flg"] == 0, axis=1)
                            flg_rej = float(np.mean(~flg_ok))
                            ok &= flg_ok
                        filt[basis] = arr[ok]
                        mc_stats[basis] = dict(mid_syn_reject_frac=round(float(np.mean(~syn_ok)), 5), mid_flg_reject_frac=round(flg_rej, 5), mid_joint_accept_frac=round(float(np.mean(ok)), 5))
                    mid = decode_4q_energy(core2["pauli_terms"], filt["Z"], filt["X"], filt["Y"], logical_8q=True, n_postselect=True)
                    mid["err_meh"] = round((mid["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                    for b in "ZXY":
                        mid["total_shots"][b] = nsh
                        mid["survival"][b] = round(mid["kept_shots"][b] / nsh, 5)
                    m_entry["with_mid_circuit_ps"] = mid
                    m_entry["mid_circuit_stats"] = mc_stats
                ex_s = f" | MID err={m_entry['with_mid_circuit_ps']['err_meh']:+.2f} surv={m_entry['with_mid_circuit_ps']['survival']}" if mode != "none" else ""
                print(f"  [m={m_steps} {mode:9s}] EOC err={eoc['err_meh']:+.2f} surv={eoc['survival']}{ex_s}", flush=True)
                d_rec["modes"][mode] = m_entry
            mc_res["depths"][f"m{m_steps}"] = d_rec
        sp["suites"]["mid_circuit"] = mc_res

    if "iceberg" in suites:
        print("\n=== [SelenePlus] Suite C: Iceberg [[8,6,2]] CAS(6e,6o) N2 (R = 2.00 A) ===", flush=True)
        fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
        core6 = build_n2_6q_triple_bond_core(fp2)
        params6, fit_err6 = fit_n2_6q_ansatz(core6)
        ice_rec = dict(
            geometry="2.00A", act_idx=core6["act_idx"], fcidump_sha256=core6["fcidump_sha256"],
            e_hf_eh=core6["e_hf_eh"], e_fci_eh=core6["e_fci_eh"], corr_meh=core6["corr_meh"],
            fit_err_meh=round(fit_err6, 4), runs={},
        )
        arrays_ice = {}
        for basis in ("Z", "X", "Y"):
            c6, c8, _ = build_iceberg_6q_matched_pair(core6, V_ice, params6, n_trotter_steps=2, dt=0.25, basis=basis, pauli_thr=0.05)
            for arm, circ, nsh in (("phys6q", c6, args.shots_phys), ("iceberg862", c8, args.shots_iceberg)):
                jname = f"ice_{arm}_{basis}"
                bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
                e_rec, raw = submit_or_harvest_selene(qnx, project, bc, stats, jname, nsh, out_dir)
                arr, _, pmeta = parse_qir_labeled_shots(raw, stats["n_qubits"], expected_shots=nsh)
                arrays_ice[(arm, basis)] = arr
                ice_rec["runs"][jname] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
        p_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("phys6q", "Z")], arrays_ice[("phys6q", "X")], arrays_ice[("phys6q", "Y")], iceberg_8q=False, n_postselect=False)
        p_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("phys6q", "Z")], arrays_ice[("phys6q", "X")], arrays_ice[("phys6q", "Y")], iceberg_8q=False, n_postselect=True)
        i_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("iceberg862", "Z")], arrays_ice[("iceberg862", "X")], arrays_ice[("iceberg862", "Y")], iceberg_8q=True, n_postselect=False)
        i_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("iceberg862", "Z")], arrays_ice[("iceberg862", "X")], arrays_ice[("iceberg862", "Y")], iceberg_8q=True, n_postselect=True)
        for d in (p_raw, p_n3, i_raw, i_n3):
            d["err_meh"] = round((d["energy_eh"] - core6["e_fci_eh"]) * 1e3, 3)
        ice_rec["analysis"] = dict(phys6q_raw=p_raw, phys6q_n3_ps=p_n3, iceberg862_stab=i_raw, iceberg862_stab_n3_ps=i_n3)
        print(f"  [ICEBERG] phys6q_N3={p_n3['err_meh']:+.2f}+/-{p_n3['energy_se_eh']*1e3:.2f} | ice_stab={i_raw['err_meh']:+.2f} | ice_N3={i_n3['err_meh']:+.2f}+/-{i_n3['energy_se_eh']*1e3:.2f} | surv={i_n3['survival']}", flush=True)
        sp["suites"]["iceberg"] = ice_rec

    if "phase_56q" in suites:
        print("\n=== [SelenePlus] Suite D: 56q Zero-Ancilla S+H Y-Quadrature Phase-Interference ===", flush=True)
        circ56, meta56 = build_n2_56q_phase_interference_circuit()
        bc56, stats56 = compile_circuit_to_qir_bc(circ56, name="n2_56q_im_phase")
        e56, raw56 = submit_or_harvest_selene(qnx, project, bc56, stats56, "n2_56q_im_phase", args.shots_56q, out_dir, use_mps=True, chi=args.chi)
        arr56, _, pmeta56 = parse_qir_labeled_shots(raw56, 56, expected_shots=args.shots_56q)
        phys56 = extract_56q_interference(arr56, meta56["primary_pair"]["i"], meta56["primary_pair"]["a"], meta56["occ_orbs"], norb=28)
        ideal_val = meta56["exact_ideal_prediction"]["two_im_cross"]
        phys56["ideal_prediction"] = ideal_val
        phys56["z_vs_ideal_sigma"] = round(abs(phys56["cross_est"] - ideal_val) / max(phys56["cross_se"], 1e-12), 3)
        sp["suites"]["phase_56q"] = dict(
            meta=meta56, stats=stats56,
            run=dict(job_id=e56["job_id"], cost_hqc=e56.get("cost_hqc"), parse=pmeta56, raw_sha256=e56.get("raw_tsv_gz_sha256")),
            physics=phys56,
        )
        print(f"  [56q] 2*Im={phys56['cross_est']:+.4f}+/-{phys56['cross_se']:.4f} (ideal={ideal_val:+.4f}, z={phys56['z_vs_zero_sigma']:.2f} sigma, surv52={phys56['spectator_52q_n_conserving_frac']*100:.1f}%)", flush=True)

    sp["updated_utc"] = datetime.now(timezone.utc).isoformat()
    sp_path.write_text(json.dumps(sp, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved SelenePlus manifest -> {sp_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
