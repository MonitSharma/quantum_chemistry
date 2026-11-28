"""Milestone 3: Quantinuum Nexus QIR-BASE runner for 72-qubit [4Fe-4S] circuits on Helios-2SC / Helios-2E ONLY.

STRICT SAFETY GUARD:
- Hard-coded allowlist: ONLY `Helios-2SC` (syntax checker) and `Helios-2E` (emulator).
- ZERO real QPU submissions (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`) are ever permitted.
- Uses verified QIR BASE bitcode submission (`pytket.qir` + `pyqir`, stripping the unused
  `declare i1 @__quantum__qis__read_result__body(ptr)` line) + `HeliosConfig` + `HeliosEmulatorConfig`
  with exact MPS `chi`, `NoErrorModel` / `QSystemErrorModel`, `n_qubits=72`, and `max_cost` cap.
- Records exact `HeliosConfig`, noise model, MPS `chi`, compiled 2Q gate count, circuit SHA-256,
  predicted/actual HQC cost, Nexus job IDs, and decoded 72-bit sample diagnostics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_helios_4fe4s_circuits import (  # noqa: E402
    ALLOWED_DEVICES,
    NA,
    NB,
    NORB,
    assert_safe_device,
    build_circuits,
)


def compile_to_qir_base_bitcode(circ) -> tuple[bytes, dict]:
    """Rebase pytket circuit to QIR-BASE-compatible native gate set and assemble QIR bitcode."""
    import pyqir
    from pytket import OpType
    from pytket.passes import AutoRebase, FullPeepholeOptimise, RemoveRedundancies
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir

    c = circ.copy()
    FullPeepholeOptimise(allow_swaps=False).apply(c)
    AutoRebase({OpType.ZZPhase, OpType.CX, OpType.Rx, OpType.Ry, OpType.Rz, OpType.H, OpType.X}).apply(c)
    RemoveRedundancies().apply(c)

    ir_str = pytket_to_qir(c, qir_format=QIRFormat.STRING, profile=QIRProfile.BASE)
    # Critical fix for Helios CIR-1002: strip unused read_result declaration
    clean_lines = [
        line for line in ir_str.splitlines()
        if "declare i1 @__quantum__qis__read_result__body(ptr)" not in line
    ]
    clean_ir = "\n".join(clean_lines) + "\n"
    mod = pyqir.Module.from_ir(pyqir.Context(), clean_ir)
    bitcode = mod.bitcode

    meta = dict(
        compiled_n_qubits=c.n_qubits,
        compiled_n_2q_gates=c.n_2qb_gates(),
        compiled_depth=c.depth(),
        compiled_depth_2q=c.depth_2q(),
        compiled_circuit_sha256=hashlib.sha256(
            json.dumps(c.to_dict(), sort_keys=True).encode("utf-8")
        ).hexdigest(),
        qir_bitcode_sha256=hashlib.sha256(bitcode).hexdigest(),
        qir_bitcode_bytes=len(bitcode),
    )
    return bitcode, meta


def parse_qir_result_tsv(res_obj, return_meta: bool = False):
    """Parse Quantinuum QIRResult (v2.1 TSV `OUTPUT\\tINT\\t<0|1>\\t<reg>[<i>]`) to int64 (alphas, betas, counts).

    Handles Quantinuum Helios-2E multi-batch (>10 shots) QIRResult quirks verified across the swarm:
    1. Results are split into `HEADER\\tschema_id\\tlabeled` chunks (~10 shots each), where chunks k >= 1
       may omit `END`/`START` separators between shots inside the chunk.
    2. Each chunk k >= 1 may prepend 1 exact bit-for-bit replay duplicate of `chunk[0][0]`
       (`len(chunk_k) == len(chunk_0) + 1` and `chunk_k[0] == chunk_0[0]`).

    Accordingly, we split on `HEADER\\tschema_id\\tlabeled`, decode `OUTPUT\\tINT` entries in exact
    per-shot strides (`2 * NORB` for per-bit `a[i]/b[i]` or `c[i]`, or `2` for packed `a`/`b`),
    and strip any leading chunk[0][0] replay duplicate on chunks k >= 1.
    """
    raw_shots = getattr(res_obj, "results", res_obj)
    if isinstance(raw_shots, str):
        full_text = raw_shots
    elif isinstance(raw_shots, (list, tuple)):
        parts = []
        for item in raw_shots:
            if isinstance(item, str):
                parts.append(item)
            elif hasattr(item, "results") and isinstance(item.results, str):
                parts.append(item.results)
            else:
                parts.append(str(item))
        full_text = "\n".join(parts)
    else:
        full_text = str(raw_shots)

    pat_reg = re.compile(r"OUTPUT\tINT\t(\d+)\t([A-Za-z0-9_]+)(?:\[(\d+)\])?")
    header_pat = re.compile(r"HEADER\tschema_id\tlabeled")
    raw_chunks = header_pat.split(full_text)
    # Keep only non-empty chunks that actually contain OUTPUT entries
    chunks = [c for c in raw_chunks if "OUTPUT\tINT\t" in c]
    if not chunks:
        chunks = [full_text]

    def _decode_chunk_stride(chunk_txt: str) -> list[tuple[int, int]]:
        matches = pat_reg.findall(chunk_txt)
        if not matches:
            return []
        has_indexed = any(idx_s != "" for _, _, idx_s in matches)
        stride = (2 * NORB) if has_indexed else 2
        shots: list[tuple[int, int]] = []
        if len(matches) % stride == 0:
            n_sh = len(matches) // stride
            for s_idx in range(n_sh):
                sl = matches[s_idx * stride : (s_idx + 1) * stride]
                a_val, b_val = None, None
                a_bits, b_bits, c_bits = {}, {}, {}
                for val_s, rname, idx_s in sl:
                    v = int(val_s)
                    if idx_s == "":
                        if rname == "a":
                            a_val = v
                        elif rname == "b":
                            b_val = v
                    else:
                        q = int(idx_s)
                        if rname == "a":
                            a_bits[q] = v
                        elif rname == "b":
                            b_bits[q] = v
                        else:
                            c_bits[q] = v
                if a_val is not None and b_val is not None:
                    shots.append((a_val, b_val))
                elif len(a_bits) == NORB and len(b_bits) == NORB:
                    a = sum((1 << q) for q in range(NORB) if a_bits.get(q, 0))
                    b = sum((1 << q) for q in range(NORB) if b_bits.get(q, 0))
                    shots.append((a, b))
                elif len(c_bits) == 2 * NORB:
                    a = sum((1 << q) for q in range(NORB) if c_bits.get(q, 0))
                    b = sum((1 << q) for q in range(NORB) if c_bits.get(NORB + q, 0))
                    shots.append((a, b))
            if len(shots) == n_sh:
                return shots
        # Fallback: split on normalized START markers
        norm = re.sub(r"(END\t\d+|START|OUTPUT\t)", r"\n\1", chunk_txt)
        blocks = norm.split("START") if "START" in norm else [norm]
        shots = []
        for blk in blocks:
            bm = pat_reg.findall(blk)
            if not bm:
                continue
            a_bits, b_bits, c_bits = {}, {}, {}
            for val_s, rname, idx_s in bm:
                v = int(val_s)
                if idx_s != "":
                    q = int(idx_s)
                    if rname == "a":
                        a_bits[q] = v
                    elif rname == "b":
                        b_bits[q] = v
                    else:
                        c_bits[q] = v
            if len(a_bits) == NORB and len(b_bits) == NORB:
                a = sum((1 << q) for q in range(NORB) if a_bits.get(q, 0))
                b = sum((1 << q) for q in range(NORB) if b_bits.get(q, 0))
                shots.append((a, b))
            elif len(c_bits) == 2 * NORB:
                a = sum((1 << q) for q in range(NORB) if c_bits.get(q, 0))
                b = sum((1 << q) for q in range(NORB) if c_bits.get(NORB + q, 0))
                shots.append((a, b))
        return shots

    decoded_chunks = [_decode_chunk_stride(ch) for ch in chunks]
    decoded_chunks = [dc for dc in decoded_chunks if dc]

    n_dups_stripped = 0
    all_shots: list[tuple[int, int]] = []
    if decoded_chunks:
        chunk0 = decoded_chunks[0]
        base_len = len(chunk0)
        first_shot = chunk0[0]
        all_shots.extend(chunk0)
        for ch in decoded_chunks[1:]:
            if len(ch) == base_len + 1 and ch[0] == first_shot:
                n_dups_stripped += 1
                all_shots.extend(ch[1:])
            else:
                all_shots.extend(ch)

    counts_map: dict[tuple[int, int], int] = {}
    for pair in all_shots:
        counts_map[pair] = counts_map.get(pair, 0) + 1

    # Fallback: QSysResult entries attribute
    if not counts_map and hasattr(res_obj, "results") and isinstance(res_obj.results, list):
        for shot in res_obj.results:
            entries = getattr(shot, "entries", None)
            if entries is None:
                continue
            bits = {}
            for tag, val in entries:
                m = re.match(r"[A-Za-z_]+\[(\d+)\]", str(tag))
                if m:
                    bits[int(m.group(1))] = int(val)
                elif isinstance(val, (list, tuple)) and len(val) == 2 * NORB:
                    for q, v in enumerate(val):
                        bits[q] = int(v)
            if len(bits) == 2 * NORB:
                a = sum((1 << q) for q in range(NORB) if bits.get(q, 0))
                b = sum((1 << q) for q in range(NORB) if bits.get(NORB + q, 0))
                counts_map[(a, b)] = counts_map.get((a, b), 0) + 1

    alphas = np.asarray([k[0] for k in counts_map], dtype=np.int64)
    betas = np.asarray([k[1] for k in counts_map], dtype=np.int64)
    cnts = np.asarray([counts_map[k] for k in counts_map], dtype=np.int64)
    meta = dict(
        n_chunks=len(decoded_chunks),
        chunk0_shots=len(decoded_chunks[0]) if decoded_chunks else 0,
        n_leading_dups_stripped=n_dups_stripped,
        total_shots_parsed=int(cnts.sum()) if len(cnts) else 0,
    )
    if return_meta:
        return alphas, betas, cnts, meta
    return alphas, betas, cnts


def analyze_samples(alphas: np.ndarray, betas: np.ndarray, cnts: np.ndarray,
                    occ_a_ref: list[int], occ_b_ref: list[int], fragments: list[list[int]]) -> dict:
    """Measure sector fidelity, orbital occupations, excitation ranks, and 4-Fe fragment correlations."""
    total_shots = int(cnts.sum()) if len(cnts) else 0
    if total_shots == 0:
        return dict(total_shots=0, unique_bitstrings=0, joint_in_sector_frac=0.0)
    pop_a = np.bitwise_count(alphas.astype(np.uint64))
    pop_b = np.bitwise_count(betas.astype(np.uint64))
    in_a = (pop_a == NA)
    in_b = (pop_b == NB)
    in_both = in_a & in_b

    ref_a = sum(1 << o for o in occ_a_ref)
    ref_b = sum(1 << o for o in occ_b_ref)
    rank_a = np.bitwise_count((alphas ^ ref_a).astype(np.uint64)) // 2
    rank_b = np.bitwise_count((betas ^ ref_b).astype(np.uint64)) // 2

    occ_a_avg = np.zeros(NORB, dtype=float)
    occ_b_avg = np.zeros(NORB, dtype=float)
    if in_both.any():
        w = cnts[in_both].astype(float)
        w /= w.sum()
        ba = ((alphas[in_both][:, None] >> np.arange(NORB)[None, :]) & 1).astype(float)
        bb = ((betas[in_both][:, None] >> np.arange(NORB)[None, :]) & 1).astype(float)
        occ_a_avg = w @ ba
        occ_b_avg = w @ bb
        sz_frag = np.zeros((in_both.sum(), 4), dtype=float)
        nf_frag = np.zeros((in_both.sum(), 4), dtype=float)
        for k, f in enumerate(fragments):
            sz_frag[:, k] = 0.5 * (ba[:, f].sum(axis=1) - bb[:, f].sum(axis=1))
            nf_frag[:, k] = ba[:, f].sum(axis=1) + bb[:, f].sum(axis=1)
        sz_corr = (sz_frag * w[:, None]).T @ sz_frag
        nf_mean = (w @ nf_frag).tolist()
    else:
        sz_corr = np.zeros((4, 4), dtype=float)
        nf_mean = [0.0] * 4

    return dict(
        total_shots=total_shots,
        unique_bitstrings=int(len(cnts)),
        shots_alpha_in_sector=int(cnts[in_a].sum()),
        shots_beta_in_sector=int(cnts[in_b].sum()),
        shots_joint_in_sector=int(cnts[in_both].sum()),
        joint_in_sector_frac=float(cnts[in_both].sum() / max(1, total_shots)),
        unique_alpha_in_sector=int(len(np.unique(alphas[in_both]))) if in_both.any() else 0,
        unique_beta_in_sector=int(len(np.unique(betas[in_both]))) if in_both.any() else 0,
        mean_rank_a_in_sector=float(np.average(rank_a[in_both], weights=cnts[in_both])) if in_both.any() else None,
        mean_rank_b_in_sector=float(np.average(rank_b[in_both], weights=cnts[in_both])) if in_both.any() else None,
        occ_a_avg=[round(float(x), 5) for x in occ_a_avg],
        occ_b_avg=[round(float(x), 5) for x in occ_b_avg],
        frag_mean_elec=[round(float(x), 4) for x in nf_mean],
        frag_sz_sz_corr=np.round(sz_corr, 4).tolist(),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params-npz", required=True, type=Path)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--device", default="Helios-2SC", choices=sorted(ALLOWED_DEVICES))
    ap.add_argument("--project", default="qat-fe4s4-swarm-m3")
    ap.add_argument("--circuits", default="baseline_lucj_1layer,spin_adapted_qre_72q,frag4_sqdmrg_seed_72q")
    ap.add_argument("--shots", type=int, default=100)
    ap.add_argument("--chi", type=int, default=64, help="MPS bond dimension chi for Helios-2E")
    ap.add_argument("--noisy", action="store_true", help="Use QSystemErrorModel instead of NoErrorModel")
    ap.add_argument("--max-cost", type=float, default=100.0, help="Per-circuit HQC max_cost cap")
    ap.add_argument("--scale", type=float, default=0.35)
    ap.add_argument("--max-2q", type=int, default=180)
    ap.add_argument("--timeout-s", type=int, default=1800)
    args = ap.parse_args()

    assert_safe_device(args.device)
    import qnexus as qnx
    from qnexus.models import (
        HeliosConfig,
        HeliosEmulatorConfig,
        HeliosRuntime,
    )
    from quantinuum_schemas.models import emulator_config as ec

    args.outdir.mkdir(parents=True, exist_ok=True)
    z = np.load(args.params_npz, allow_pickle=True)
    h1 = np.asarray(z["h1"], dtype=np.float64)
    g2_mock = np.zeros((NORB, NORB, NORB, NORB), dtype=np.float64)
    kmat = np.asarray(z["kmat"], dtype=np.float64)
    jmat = np.asarray(z["jmat"], dtype=np.float64)
    for i in range(NORB):
        for j in range(NORB):
            g2_mock[i, i, j, j] = jmat[i, j]
            g2_mock[i, j, j, i] = kmat[i, j]
    labels = np.asarray(z["labels"], dtype=np.int64)

    built = build_circuits(h1, g2_mock, labels, scale=args.scale, max_2q_budget=args.max_2q)
    selected = [s.strip() for s in args.circuits.split(",") if s.strip()]

    proj = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(proj)

    if args.device == "Helios-2SC":
        backend_cfg = HeliosConfig(system_name="Helios-2SC")
    else:
        # Note: all .seed fields MUST be None for Helios-2E
        sim_obj = ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=args.chi)
        err_obj = ec.QSystemErrorModel() if args.noisy else ec.NoErrorModel()
        backend_cfg = HeliosConfig(
            system_name="Helios-2E",
            emulator_config=HeliosEmulatorConfig(
                simulator=sim_obj,
                error_model=err_obj,
                runtime=HeliosRuntime(),
            ),
        )

    tag_suffix = f"{args.device}_chi{args.chi}_{'noisy' if args.noisy else 'ideal'}" if args.device == "Helios-2E" else args.device
    receipt = dict(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        device_name=args.device,
        is_real_qpu=False,
        zero_real_qpu_guard="ENFORCED_ALLOWLIST_HELIOS_2SC_2E_ONLY",
        backend_config=backend_cfg.model_dump(mode="json") if hasattr(backend_cfg, "model_dump") else str(backend_cfg),
        shots=args.shots,
        chi=args.chi if args.device == "Helios-2E" else None,
        noisy=bool(args.noisy) if args.device == "Helios-2E" else False,
        max_cost_cap=args.max_cost,
        scale=args.scale,
        max_2q=args.max_2q,
        params_npz=str(args.params_npz),
        params_sha256=hashlib.sha256(args.params_npz.read_bytes()).hexdigest(),
        circuits={},
    )

    for cname in selected:
        info = built[cname]
        t0 = time.time()
        bitcode, qir_meta = compile_to_qir_base_bitcode(info["circuit"])
        tag = f"fe4s4_{cname}_{tag_suffix}_{int(t0)}"
        qir_ref = qnx.qir.upload(qir=bitcode, name=tag)

        entry = dict(
            raw_n_qubits=info["n_qubits"],
            raw_n_2q_gates=info["n_2q_gates"],
            raw_depth_2q=info["depth_2q"],
            raw_circuit_sha256=info["circuit_sha256"],
            qir_ref_id=str(qir_ref.id),
            compile_wall_s=round(time.time() - t0, 2),
            fragments=info["fragments"],
            **qir_meta,
        )

        t_exec = time.time()
        exec_job = qnx.start_execute_job(
            programs=[qir_ref],
            n_shots=[args.shots],
            n_qubits=[2 * NORB],
            max_cost=[args.max_cost],
            backend_config=backend_cfg,
            name=f"exec_{tag}",
        )
        qnx.jobs.wait_for(exec_job, timeout=args.timeout_s)
        status = qnx.jobs.status(exec_job)
        cost_val = getattr(status, "cost", None)
        entry["nexus_cost_hqc"] = float(cost_val) if cost_val is not None else None
        entry["execute_job_id"] = str(exec_job.id)
        entry["execute_wall_s"] = round(time.time() - t_exec, 2)

        entry["job_status"] = str(getattr(status, "status", status))
        res_list = qnx.jobs.results(exec_job)
        if res_list:
            res_obj = res_list[0].download_result()
            alphas, betas, cnts = parse_qir_result_tsv(res_obj)
            sample_path = args.outdir / f"samples_{cname}_{tag_suffix}.npz"
            np.savez_compressed(
                sample_path,
                alphas=alphas, betas=betas, counts=cnts,
                occ_a_ref=np.array(info["occ_a_ref"]), occ_b_ref=np.array(info["occ_b_ref"]),
                fragments=np.array(info["fragments"]),
            )
            diag = analyze_samples(alphas, betas, cnts, info["occ_a_ref"], info["occ_b_ref"], info["fragments"])
            entry["samples_file"] = str(sample_path)
            entry["sample_diagnostics"] = diag
        else:
            diag = dict(total_shots=0, joint_in_sector_frac=0.0)
            entry["samples_file"] = None
            entry["sample_diagnostics"] = {"note": "syntax-check backend returns no shot samples"}
        receipt["circuits"][cname] = entry

        print(
            f"[{tag_suffix}] {cname}: status={entry['job_status']} 2Q={entry['compiled_n_2q_gates']} "
            f"depth2Q={entry['compiled_depth_2q']} hqc={entry['nexus_cost_hqc']} shots={diag['total_shots']} "
            f"in_sector={diag['joint_in_sector_frac']:.3f} "
            f"uniq_a/b={diag.get('unique_alpha_in_sector', 0)}/{diag.get('unique_beta_in_sector', 0)}",
            flush=True,
        )

    out_json = args.outdir / f"helios_receipt_{tag_suffix}.json"
    out_json.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("Wrote receipt:", out_json, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
