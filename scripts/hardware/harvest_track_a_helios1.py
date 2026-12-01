"""Status checker & bit-exact harvester for Track A Quantinuum Helios-1 hardware jobs.

Supports both Quantinuum QIRResult v2.1 labeled formats:
  - Real Helios-1 QPU:    `OUTPUT\\tRESULT\\t<0|1>\\t<reg>[<i>]` (delimited by START / END per shot)
  - Helios-2E emulator:   `OUTPUT\\tINT\\t<0|1>\\t<reg>[<i>]`

Verifies exact shot counts (all 500 shots, every bit index present per shot), archives raw verbatim
TSV output (`.tsv.gz`) + decoded `.npz` arrays with SHA-256 hashes, and computes all physics metrics.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))

from run_helios_4fe4s_nexus import analyze_samples  # noqa: E402
from run_track_a_helios1 import extract_40q_interference, sha256_file  # noqa: E402

_LINE_RE = re.compile(r"OUTPUT\t(?:RESULT|INT)\t([01])\t([A-Za-z0-9_]+)\[(\d+)\]")


def _extract_dedup_shots(raw_txt: str, stride: int) -> tuple[list[list[tuple[str, str, str]]], dict]:
    """Extract shots of `stride` register entries and drop verified Nexus multi-chunk shot-0 replays.

    Quantinuum Nexus QIRResult v2.1 splits large jobs across multiple `HEADER\\tschema_id\\tlabeled`
    chunks; empirically on real Helios-1 (500-shot jobs), chunk 2 prepends a single bitwise copy
    of chunk 1's shot 0 (yielding 501 raw shots). We verify exact bitwise equality before dropping.
    """
    chunks = [c for c in raw_txt.split("HEADER\tschema_id\tlabeled") if c.strip()]
    if not chunks:
        chunks = [raw_txt]

    all_shots: list[list[tuple[str, str, str]]] = []
    first_shot_key: tuple[tuple[str, int, int], ...] | None = None
    chunk_raw_counts: list[int] = []
    dropped_replays = 0

    for ci, ch in enumerate(chunks):
        matches = _LINE_RE.findall(ch)
        if not matches:
            continue
        assert len(matches) % stride == 0, (
            f"Chunk {ci} entry count {len(matches)} not divisible by stride {stride}"
        )
        n_ch = len(matches) // stride
        chunk_raw_counts.append(n_ch)
        for s in range(n_ch):
            blk = matches[s * stride : (s + 1) * stride]
            sig = tuple(sorted((reg, int(idx_s), int(val_s)) for val_s, reg, idx_s in blk))
            if first_shot_key is None:
                first_shot_key = sig
            elif ci > 0 and s == 0 and sig == first_shot_key:
                dropped_replays += 1
                continue
            all_shots.append(blk)

    meta = dict(
        raw_chunks=len(chunk_raw_counts),
        raw_shots_per_chunk=chunk_raw_counts,
        raw_shots_before_dedup=int(sum(chunk_raw_counts)),
        chunk_boundary_replay_duplicates_dropped=int(dropped_replays),
        total_shots_parsed=int(len(all_shots)),
        raw_entries_dedup=int(len(all_shots) * stride),
    )
    return all_shots, meta


def parse_helios_qir_shots_72q(raw_txt: str, norb: int = 36) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    """Parse real Helios-1 QIRResult (a[0..35], b[0..35]) into deduplicated (alphas, betas, counts)."""
    stride = 2 * norb
    shots, meta = _extract_dedup_shots(raw_txt, stride=stride)
    pair_counts: dict[tuple[int, int], int] = {}
    for s, blk in enumerate(shots):
        a_bits = 0
        b_bits = 0
        seen_a = 0
        seen_b = 0
        for val_s, reg, idx_s in blk:
            val = int(val_s)
            idx = int(idx_s)
            if reg == "a":
                if val:
                    a_bits |= (1 << idx)
                seen_a += 1
            elif reg == "b":
                if val:
                    b_bits |= (1 << idx)
                seen_b += 1
            else:
                raise ValueError(f"Unexpected register {reg!r} in 72q shot {s}")
        assert seen_a == norb and seen_b == norb, f"Shot {s} incomplete: a={seen_a}, b={seen_b}"
        key = (a_bits, b_bits)
        pair_counts[key] = pair_counts.get(key, 0) + 1

    items = sorted(pair_counts.items(), key=lambda kv: -kv[1])
    alphas = np.array([k[0] for k, _ in items], dtype=np.int64)
    betas = np.array([k[1] for k, _ in items], dtype=np.int64)
    counts = np.array([v for _, v in items], dtype=np.int64)
    meta["unique_bitstrings"] = int(len(items))
    return alphas, betas, counts, meta


def parse_helios_qir_shots_40q(raw_txt: str, n_qubits: int = 40) -> tuple[np.ndarray, dict]:
    """Parse real Helios-1 QIRResult (c[0..39]) into (n_shots, 40) uint8 array."""
    shots, meta = _extract_dedup_shots(raw_txt, stride=n_qubits)
    arr = np.zeros((len(shots), n_qubits), dtype=np.uint8)
    for s, blk in enumerate(shots):
        seen = 0
        for val_s, _reg, idx_s in blk:
            q = int(idx_s)
            arr[s, q] = int(val_s)
            seen += 1
        assert seen == n_qubits, f"40q shot {s} incomplete: {seen}"
    return arr, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--from-archive",
        action="store_true",
        help="Deterministically re-decode from archived .tsv.gz files without calling Nexus.",
    )
    args = ap.parse_args()

    out_dir = ROOT / "results/hardware_track_a_helios1"
    rec_path = out_dir / "latest_submitted_jobs.json"
    summary = json.loads(rec_path.read_text(encoding="utf-8"))

    qnx = None
    if not args.from_archive:
        import qnexus as qnx  # type: ignore

        print(f"Nexus domain: {qnx.config.CONFIG.domain} | project: {summary['project']}")
    else:
        print(f"Offline deterministic re-decode from archived .tsv.gz | project: {summary['project']}")

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    any_completed = False

    for key, tag in (("track_a1_fe4s4_72q", "a1"), ("track_a2_fe2s2_40q_im", "a2")):
        rec = summary["experiments"].get(key)
        if not rec or not rec.get("submitted_hw_job_id"):
            continue

        if args.from_archive:
            raw_gz = Path(rec["raw_tsv_gz"])
            if not raw_gz.is_absolute():
                raw_gz = ROOT / raw_gz
            with gzip.open(raw_gz, "rt", encoding="utf-8") as gz:
                raw_txt = gz.read()
            cost = float(rec["helios1_hw"]["cost_hqc"])
            any_completed = True
            npz_path = out_dir / f"{key}_helios1_500shots_dedup.npz"
        else:
            jid = rec["submitted_hw_job_id"]
            job = qnx.jobs.get(id=jid)
            st = qnx.jobs.status(job)
            cost = None
            try:
                cost = float(qnx.jobs.cost(job))
            except Exception:
                pass
            print(
                f"\n[{key}] job_id={jid} status={st.status} qpos={getattr(st, 'queue_position', None)} "
                f"cost_hqc={cost} err={getattr(st, 'error_detail', None)}"
            )
            rec["helios1_hw"] = dict(
                system_name="Helios-1",
                target_region=summary.get("target_region", "us"),
                job_id=jid,
                status=str(st.status),
                queue_position=getattr(st, "queue_position", None),
                error_detail=getattr(st, "error_detail", None),
                cost_hqc=cost,
                completed_time_utc=str(getattr(st, "completed_time", None)),
                checked_utc=datetime.now(timezone.utc).isoformat(),
            )
            if "COMPLETED" not in str(st.status):
                continue

            any_completed = True
            res_obj = qnx.jobs.results(job)[0].download_result()
            raw_txt = res_obj.results if hasattr(res_obj, "results") else str(res_obj)

            raw_gz = out_dir / f"{key}_helios1_raw_{ts}.tsv.gz"
            with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                gz.write(raw_txt)
            npz_path = out_dir / f"{key}_helios1_500shots_dedup.npz"

        if tag == "a1":
            alphas, betas, counts, pmeta = parse_helios_qir_shots_72q(raw_txt, norb=36)
            assert pmeta["total_shots_parsed"] == 500, f"Expected 500 shots, got {pmeta}"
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
            diag["vs_ibm_kingston_survival_ratio"] = round(diag["joint_in_sector_frac"] / 0.000094, 1)
            rec["parse_meta"] = pmeta
            rec["raw_tsv_gz"] = raw_gz.relative_to(ROOT).as_posix()
            rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)
            rec["raw_shots_npz"] = npz_path.relative_to(ROOT).as_posix()
            rec["raw_shots_sha256"] = sha256_file(npz_path)
            rec["physics"] = diag
            print(
                f"  >>> REAL HELIOS-1 A1 (72q [4Fe-4S], {pmeta['total_shots_parsed']} exact shots "
                f"[dropped {pmeta['chunk_boundary_replay_duplicates_dropped']} chunk-boundary replay], {cost:.2f} HQC):\n"
                f"      Joint (27,27) survival = {diag['joint_in_sector_frac']*100:.2f}% "
                f"({diag['shots_joint_in_sector']}/{diag['total_shots']}) = {diag['vs_ibm_kingston_survival_ratio']:,.1f}x ibm_kingston!\n"
                f"      Alpha survival = {diag['shots_alpha_in_sector']}/{diag['total_shots']} "
                f"({diag['shots_alpha_in_sector']/diag['total_shots']*100:.2f}%) "
                f"| Beta survival = {diag['shots_beta_in_sector']}/{diag['total_shots']} "
                f"({diag['shots_beta_in_sector']/diag['total_shots']*100:.2f}%)\n"
                f"      Inferred pairing = {diag['inferred_pairing']} | scores = {pscores}\n"
                f"      Fragment mean electrons = {diag['frag_mean_elec']}\n"
                f"      Inter-Fe <Sz_a Sz_b> = {diag['frag_sz_sz_corr']}"
            )
        else:
            shots_arr, pmeta = parse_helios_qir_shots_40q(raw_txt, n_qubits=40)
            assert pmeta["total_shots_parsed"] == 500, f"Expected 500 shots, got {pmeta}"
            np.savez_compressed(npz_path, shots=shots_arr)
            phys = extract_40q_interference(shots_arr, 14, 14, 15, 15, norb=20, n_occ=15)
            ideal_val = 0.16278
            z_vs_ideal = abs(phys["cross_est"] - ideal_val) / phys["cross_se"] if phys["cross_se"] > 0 else 0.0
            phys["ideal_prediction"] = ideal_val
            phys["z_vs_ideal_sigma"] = round(float(z_vs_ideal), 3)
            rec["parse_meta"] = pmeta
            rec["raw_tsv_gz"] = raw_gz.relative_to(ROOT).as_posix()
            rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)
            rec["raw_shots_npz"] = npz_path.relative_to(ROOT).as_posix()
            rec["raw_shots_sha256"] = sha256_file(npz_path)
            rec["physics"] = phys
            print(
                f"  >>> REAL HELIOS-1 A2 (40q [2Fe-2S] Zero-Ancilla S+H Phase Interference, "
                f"{pmeta['total_shots_parsed']} exact shots "
                f"[dropped {pmeta['chunk_boundary_replay_duplicates_dropped']} chunk-boundary replay], {cost:.2f} HQC):\n"
                f"      2*Im(c_HF* c_Dk) = {phys['cross_est']:+.4f} +/- {phys['cross_se']:.4f} "
                f"(exact ideal = {ideal_val:+.4f}, agreement = {z_vs_ideal:.2f} sigma)\n"
                f"      Detection vs zero = {phys['z_vs_zero_sigma']:.2f} sigma!!\n"
                f"      Constructive n+ = {phys['n_plus']}/{phys['n_shots']} ({phys['p_plus']*100:.2f}%) "
                f"vs Destructive n- = {phys['n_minus']}/{phys['n_shots']} ({phys['p_minus']*100:.2f}%) "
                f"| ratio = {phys['ratio_plus_over_minus']:.2f}x\n"
                f"      Core spectator survival (20 core qubits) = {phys['core_spectator_survival_frac']*100:.2f}%"
            )

    summary["last_harvest_check_utc"] = datetime.now(timezone.utc).isoformat()
    summary["total_real_helios1_hqc"] = round(
        sum(
            float(summary["experiments"][k].get("helios1_hw", {}).get("cost_hqc") or 0.0)
            for k in summary["experiments"]
        ),
        3,
    )
    rec_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if any_completed:
        out_final = out_dir / "track_a_helios1_HARVESTED_FINAL.json"
        out_final.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"\n=== ALL HARVESTED (500 EXACT SHOTS EACH)! Total real Helios-1 HQC = {summary['total_real_helios1_hqc']} -> {out_final} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
