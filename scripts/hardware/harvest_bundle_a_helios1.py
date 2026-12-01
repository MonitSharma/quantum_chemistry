"""Status checker & bit-exact harvester for Bundle A real Quantinuum Helios-1 jobs (Track B + Track C).

Includes verified Quantinuum Nexus QIRResult v2.1 multi-chunk shot-0 deduplication,
archives verbatim `.tsv.gz` + deduplicated `.npz` with SHA-256 hashes, and decodes:
  - Track B (4 jobs, 20q): Sz=0 survival, Fe_Sz(t) & inter-Fe correlations vs exact & Trotter curves.
  - Track C (12 jobs, 4q & 8q): ZZZZ/XXXX/YYYY stabilizer survival & exact E_phys vs E_log(m=0,3).
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/track_b"))

from harvest_track_a_helios1 import _extract_dedup_shots  # noqa: E402
from run_track_a_helios1 import sha256_file  # noqa: E402
from run_track_b_helios2e import analyze_20q_shots  # noqa: E402
from submit_bundle_a_helios1 import decode_n2_energy_from_shots  # noqa: E402


def parse_shots_uint8(raw_txt: str, n_qubits: int) -> tuple[np.ndarray, dict]:
    shots, meta = _extract_dedup_shots(raw_txt, stride=n_qubits)
    arr = np.zeros((len(shots), n_qubits), dtype=np.uint8)
    for s, blk in enumerate(shots):
        seen = 0
        for val_s, _reg, idx_s in blk:
            arr[s, int(idx_s)] = int(val_s)
            seen += 1
        assert seen == n_qubits, f"Shot {s} incomplete: {seen} vs {n_qubits}"
    return arr, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-archive", action="store_true", help="Re-decode deterministically from archived .tsv.gz")
    args = ap.parse_args()

    out_dir = ROOT / "results/hardware_bundle_a_helios1"
    ledger_path = out_dir / "bundle_a_submitted_jobs.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))

    qnx = None
    if not args.from_archive:
        import qnexus as qnx  # type: ignore

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    n_done = 0
    n_tot = len(ledger["track_b_jobs"]) + len(ledger["track_c_jobs"])
    tot_hqc = 0.0

    # --- Harvest Track B ---
    print("=== Track B (4 real Helios-1 jobs, 20q [4Fe-4S] quench) ===")
    for rec in ledger["track_b_jobs"]:
        jid = rec["job_id"]
        tag = f"tb_t{str(rec['t']).replace('.', 'p')}"
        if args.from_archive:
            if not rec.get("raw_tsv_gz"):
                continue
            raw_gz = ROOT / rec["raw_tsv_gz"]
            with gzip.open(raw_gz, "rt", encoding="utf-8") as gz:
                raw_txt = gz.read()
            cost = float(rec.get("helios1_hw", {}).get("cost_hqc") or 0.0)
            status_s = "JobStatusEnum.COMPLETED"
        else:
            job = qnx.jobs.get(id=jid)
            st = qnx.jobs.status(job)
            status_s = str(st.status)
            cost = None
            try:
                cost = float(qnx.jobs.cost(job))
            except Exception:
                pass
            rec["helios1_hw"] = dict(
                status=status_s,
                queue_position=getattr(st, "queue_position", None),
                cost_hqc=cost,
                completed_time_utc=str(getattr(st, "completed_time", None)),
                checked_utc=datetime.now(timezone.utc).isoformat(),
            )
            if "COMPLETED" not in status_s:
                print(f"  [t={rec['t']:.1f}] {jid} -> {status_s} (qpos={getattr(st, 'queue_position', None)})")
                continue
            res_obj = qnx.jobs.results(job)[0].download_result()
            raw_txt = res_obj.results if hasattr(res_obj, "results") else str(res_obj)
            raw_gz = out_dir / f"{tag}_helios1_raw_{ts}.tsv.gz"
            with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                gz.write(raw_txt)
            rec["raw_tsv_gz"] = raw_gz.relative_to(ROOT).as_posix()
            rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)

        n_done += 1
        tot_hqc += float(cost or 0.0)
        arr, pmeta = parse_shots_uint8(raw_txt, n_qubits=20)
        npz_path = out_dir / f"{tag}_helios1_dedup.npz"
        np.savez_compressed(npz_path, shots=arr)
        meas = analyze_20q_shots(arr)
        ideal_sz = np.array(rec["ideal_circuit_obs"]["fe_sz"])
        mae_raw = float(np.mean(np.abs(np.array(meas["raw"]["fe_sz"]) - ideal_sz)))
        mae_ps = float(np.mean(np.abs(np.array(meas["postselected_sz0"]["fe_sz"]) - ideal_sz)))
        rec["parse_meta"] = pmeta
        rec["raw_shots_npz"] = npz_path.relative_to(ROOT).as_posix()
        rec["raw_shots_sha256"] = sha256_file(npz_path)
        rec["physics"] = dict(measured=meas, mae_raw=round(mae_raw, 5), mae_ps=round(mae_ps, 5))
        print(
            f"  [t={rec['t']:.1f}] COMPLETED ({pmeta['total_shots_parsed']} sh, {cost:.2f} HQC) | "
            f"Sz=0 surv={meas['sz0_survival_frac']*100:.1f}% | "
            f"Fe_Sz={meas['postselected_sz0']['fe_sz']} vs ideal={rec['ideal_circuit_obs']['fe_sz']} | MAE={mae_ps:.4f}"
        )

    # --- Harvest Track C ---
    print("\n=== Track C Stage 2 (12 real Helios-1 jobs, stretched N2 4q vs [[4,2,2]]x2 8q) ===")
    c_arrays: dict[tuple[int, str, str], np.ndarray] = {}
    for rec in ledger["track_c_jobs"]:
        jid = rec["job_id"]
        tag = f"tc_m{rec['m_steps']}_{rec['kind']}_{rec['basis']}"
        if args.from_archive:
            if not rec.get("raw_tsv_gz"):
                continue
            raw_gz = ROOT / rec["raw_tsv_gz"]
            with gzip.open(raw_gz, "rt", encoding="utf-8") as gz:
                raw_txt = gz.read()
            cost = float(rec.get("helios1_hw", {}).get("cost_hqc") or 0.0)
        else:
            job = qnx.jobs.get(id=jid)
            st = qnx.jobs.status(job)
            status_s = str(st.status)
            cost = None
            try:
                cost = float(qnx.jobs.cost(job))
            except Exception:
                pass
            rec["helios1_hw"] = dict(
                status=status_s,
                queue_position=getattr(st, "queue_position", None),
                cost_hqc=cost,
                completed_time_utc=str(getattr(st, "completed_time", None)),
                checked_utc=datetime.now(timezone.utc).isoformat(),
            )
            if "COMPLETED" not in status_s:
                print(f"  [{tag}] {jid} -> {status_s} (qpos={getattr(st, 'queue_position', None)})")
                continue
            res_obj = qnx.jobs.results(job)[0].download_result()
            raw_txt = res_obj.results if hasattr(res_obj, "results") else str(res_obj)
            raw_gz = out_dir / f"{tag}_helios1_raw_{ts}.tsv.gz"
            with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                gz.write(raw_txt)
            rec["raw_tsv_gz"] = raw_gz.relative_to(ROOT).as_posix()
            rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)

        n_done += 1
        tot_hqc += float(cost or 0.0)
        arr, pmeta = parse_shots_uint8(raw_txt, n_qubits=int(rec["n_qubits"]))
        npz_path = out_dir / f"{tag}_helios1_dedup.npz"
        np.savez_compressed(npz_path, shots=arr)
        rec["parse_meta"] = pmeta
        rec["raw_shots_npz"] = npz_path.relative_to(ROOT).as_posix()
        rec["raw_shots_sha256"] = sha256_file(npz_path)
        c_arrays[(rec["m_steps"], rec["kind"], rec["basis"])] = arr
        print(f"  [{tag}] COMPLETED ({pmeta['total_shots_parsed']} sh, {cost:.2f} HQC)")

    # Decode combined Track C energies whenever all 3 bases (Z, X, Y) are complete for a (m_steps, kind)
    pauli_terms = ledger["track_c_n2_core"]["pauli_terms"]
    e_fci = float(ledger["track_c_n2_core"]["e_fci_eh"])
    c_summary = {}
    for m_steps in (0, 3):
        for kind in ("phys_4q", "log_8q"):
            if all((m_steps, kind, b) in c_arrays for b in ("Z", "X", "Y")):
                dec = decode_n2_energy_from_shots(
                    pauli_terms,
                    c_arrays[(m_steps, kind, "Z")],
                    c_arrays[(m_steps, kind, "X")],
                    c_arrays[(m_steps, kind, "Y")],
                    logical_8q=(kind == "log_8q"),
                )
                dec["err_vs_fci_meh"] = round((dec["energy_eh"] - e_fci) * 1e3, 3)
                c_summary[f"m{m_steps}_{kind}"] = dec
                print(
                    f"  >>> DECODED Track C m={m_steps} {kind}: E = {dec['energy_eh']:.6f} +/- {dec['energy_se_eh']:.6f} Eh "
                    f"(err vs FCI = {dec['err_vs_fci_meh']:+.2f} mEh) | surv={dec['survival']}"
                )

    ledger["track_c_decoded_summary"] = c_summary
    ledger["completed_jobs"] = n_done
    ledger["total_jobs"] = n_tot
    ledger["total_billed_hqc"] = round(tot_hqc, 3)
    ledger["last_harvest_utc"] = datetime.now(timezone.utc).isoformat()
    ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    if n_done == n_tot:
        final_path = out_dir / "bundle_a_helios1_HARVESTED_FINAL.json"
        final_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        print(f"\n=== ALL {n_done}/{n_tot} BUNDLE A JOBS HARVESTED! Total HQC = {tot_hqc:.2f} -> {final_path} ===")
    else:
        print(f"\nProgress: {n_done}/{n_tot} completed (billed so far: {tot_hqc:.2f} HQC).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
