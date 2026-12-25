"""Track B: Helios-1SC Exact HQC Quotes + Unlimited Helios-1E Noisy-Emulator Campaign (20q-36q).

NON-NEGOTIABLE SAFETY GUARDRAIL:
  Real QPU execution (`Helios-1`, `Helios-2`, `H2-*`) is UNCONDITIONALLY BLOCKED.
  Every submission asserts `device in {"Helios-1E", "Helios-1SC", "Helios-2SC"}` and
  `not cfg.targets_hardware_device()`. Always uses `target_region="us"` for `Helios-1*`.

Stages:
  - `--stage quotes`: Free `Helios-1SC` exact HQC quotes (at 500 shots) for all 20q, 24q, 28q,
    32q, 36q circuits (`n_steps in {3, 4, 6}` plus schedule `t=0.8/1st`, `t=1.6/2st` and 32q/36q
    bridging-sulfur ablation circuits at `t=2.5, n_steps=3`). Writes:
      - `results/track_b_spin_dynamics/helios1sc_quotes_manifest.json`
      - `results/track_b_spin_dynamics/future_helios1_blueprint.json` (turnkey hardware replay
        blueprint with saved circuit dicts & SHA-256 digests!)
  - `--stage emulate`: Unlimited `Helios-1E` noisy-emulator (`QSystemErrorModel`) runs
    (`>= 500` shots/point, strict QIRResult v2.1 chunk-0 dedup parser accepting RESULT/INT labels,
    exact shot count assertion, raw `.tsv.gz` + decoded `.npz` + SHA-256 digests!) across:
      - `20q` (`t in {0.8, 1.6, 2.5, 4.0}`, `n_steps in {1, 2, 3, 4}`) vs real Dec 2 `Helios-1`
      - `24q` and `28q` (`t in {0.8, 1.6, 2.5, 4.0}`, `n_steps in {1, 2, 3, 4}`)
      - `32q` (648 RZZ at `t=2.5`) and `36q` (792 RZZ at `t=2.5`) at `t in {0.8, 1.6, 2.5, 4.0}`
      - `32q` and `36q` gate-count-matched bridging-S pathway-ablation intervention at `t=2.5, 3st`
  - `--stage harvest`: Re-reads any in-flight/completed jobs recorded in the manifest without
    submitting new jobs.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "results").exists():
    ROOT = Path("/home/hclau/quantum_chemistry_main")
for _cand in (Path(__file__).resolve().parent, ROOT / "scripts/track_b", ROOT / "scripts/fe2s2_swarm"):
    if _cand.exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from benchmark_fe4s4_spin_ligand_dynamics import build_ab_initio_spin_ligand_model  # noqa: E402
from mps_tebd_solver import design_bridging_s_ablation  # noqa: E402
from run_track_b_helios2e import add_heisenberg_3zz, verify_heisenberg_3zz_identity  # noqa: E402

ALLOWED_DEVICES = frozenset({"Helios-1E", "Helios-1SC", "Helios-2SC"})
EMULATOR_DEVICES = frozenset({"Helios-1E"})
DEFAULT_PROJECT = "qchem-track-b-spin-dynamics"

_OUT_LINE_RE = re.compile(r"OUTPUT\t(?:RESULT|INT)\t([01])\t([A-Za-z0-9_]+)\[(\d+)\]")


def assert_allowed_device(device: str, cfg=None) -> None:
    if device not in ALLOWED_DEVICES:
        raise RuntimeError(
            f"SAFETY BLOCK: device={device!r} is forbidden! Allowed={sorted(ALLOWED_DEVICES)}. "
            "Cumulative real Helios-1 QPU spend is permanently capped at 5,073.44 HQC."
        )
    if cfg is not None:
        sname = getattr(cfg, "system_name", None)
        if sname not in ALLOWED_DEVICES:
            raise RuntimeError(f"SAFETY BLOCK: config system_name={sname!r} forbidden!")
        if hasattr(cfg, "targets_hardware_device") and cfg.targets_hardware_device():
            raise RuntimeError(f"SAFETY BLOCK: config targets real hardware device ({sname!r})!")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_qir_strict_dedup(raw_txt: str, n_qubits: int, expected_shots: int) -> tuple[np.ndarray, dict]:
    """Strict labeled QIRResult v2.1 parser (RESULT or INT) with verified chunk-boundary shot-0 dedup.

    Mirrors `scripts/fe4s4_swarm/spsci/nexus_check.py`:
      - Splits on `HEADER\\tschema_id`.
      - Every OUTPUT line must match `OUTPUT\\t(RESULT|INT)\\t<0|1>\\t<reg>[<idx>]`.
      - Every shot must hold every distinct bit index 0..n_qubits-1 exactly once.
      - For chunk >= 1, drops shot 0 ONLY if it is bit-for-bit identical to chunk 0 shot 0.
      - Verifies final shot count == expected_shots.
    """
    if "HEADER\tschema_id" in raw_txt:
        parts = raw_txt.split("HEADER\tschema_id")[1:]
    else:
        parts = [raw_txt]

    chunks: list[list[tuple[int, ...]]] = []
    chunk_raw_sizes: list[int] = []
    dropped = 0
    for ci, part in enumerate(parts):
        rec = _OUT_LINE_RE.findall(part)
        n_out_lines = part.count("OUTPUT\t")
        if n_out_lines == 0:
            continue
        assert len(rec) == n_out_lines, (
            f"Unrecognized OUTPUT records in chunk {ci}: matched={len(rec)} vs lines={n_out_lines}"
        )
        assert len(rec) % n_qubits == 0, (
            f"Chunk {ci} record count {len(rec)} not divisible by n_qubits={n_qubits}"
        )
        n_ch = len(rec) // n_qubits
        chunk_raw_sizes.append(n_ch)
        shots_ch: list[tuple[int, ...]] = []
        for k in range(n_ch):
            blk = rec[k * n_qubits : (k + 1) * n_qubits]
            row = [0] * n_qubits
            seen = set()
            for val_s, reg, idx_s in blk:
                idx = int(idx_s)
                assert 0 <= idx < n_qubits, f"Out-of-range bit index {idx} in chunk {ci} shot {k}"
                key = (reg, idx)
                assert key not in seen, f"Duplicate label {key} in chunk {ci} shot {k}"
                seen.add(key)
                row[idx] = int(val_s)
            assert len(seen) == n_qubits, f"Missing labels in chunk {ci} shot {k}: {len(seen)} != {n_qubits}"
            shots_ch.append(tuple(row))
        if chunks and shots_ch and shots_ch[0] == chunks[0][0]:
            shots_ch = shots_ch[1:]
            dropped += 1
        chunks.append(shots_ch)

    flat = [s for ch in chunks for s in ch]
    arr = np.array(flat, dtype=np.uint8) if flat else np.zeros((0, n_qubits), dtype=np.uint8)
    meta = {
        "n_chunks": len(chunks),
        "chunk_raw_sizes": chunk_raw_sizes,
        "chunk_dedup_sizes": [len(ch) for ch in chunks],
        "repeated_first_shots_dropped": int(dropped),
        "total_shots_parsed": int(len(arr)),
        "expected_shots": int(expected_shots),
    }
    assert len(arr) == expected_shots, f"Shot count mismatch: parsed={len(arr)} != expected={expected_shots} | {meta}"
    return arr, meta


def build_spin_ligand_circuit(init_bits: list[int], edges: list[tuple[int, int, float]], t: float, n_steps: int):
    """Build exact 0-CX / 0-SWAP 3-ZZPhase 1st-order Trotter circuit for (20+n_S) qubits."""
    from pytket import Circuit

    nq = len(init_bits)
    c = Circuit(nq, nq)
    for q, b in enumerate(init_bits):
        if int(b) == 1:
            c.X(q)
    if t > 0.0 and n_steps > 0:
        dt = t / n_steps
        for _ in range(n_steps):
            for i, j, jij in edges:
                add_heisenberg_3zz(c, i, j, dt * jij)
    c.measure_all()
    return c


def compile_circuit_to_qir(circ, name: str) -> tuple[bytes, dict]:
    """Compile pytket Circuit to Helios QIR BASE bitcode preserving native ZZPhase."""
    import pyqir
    from pytket import OpType
    from pytket.passes import AutoRebase, RemoveRedundancies
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir

    c = circ.copy()
    AutoRebase({OpType.ZZPhase, OpType.CX, OpType.Rx, OpType.Ry, OpType.Rz, OpType.H, OpType.X}).apply(c)
    RemoveRedundancies().apply(c)
    ir = pytket_to_qir(c, name=name, qir_format=QIRFormat.STRING, profile=QIRProfile.BASE)
    clean_lines = [ln for ln in ir.splitlines() if "__quantum__qis__read_result__body" not in ln]
    clean_ir = "\n".join(clean_lines) + "\n"
    bc = pyqir.Module.from_ir(pyqir.Context(), clean_ir).bitcode
    stats = {
        "n_qubits": int(c.n_qubits),
        "n_bits": int(c.n_bits),
        "n_gates": int(c.n_gates),
        "n_2qb_gates": int(c.n_2qb_gates()),
        "n_rzz": int(c.n_gates_of_type(OpType.ZZPhase)),
        "n_cx": int(c.n_gates_of_type(OpType.CX)),
        "depth": int(c.depth()),
        "depth_2qb": int(c.depth_by_type({OpType.ZZPhase, OpType.CX})),
        "qir_sha256": sha256_bytes(bc),
        "qir_bytes": len(bc),
    }
    return bc, stats


def analyze_nq_shots(shots: np.ndarray, init_bits: list[int]) -> dict:
    """Analyze (n_shots, nq) shots for Sz=0 post-selection, <Sz_Fe>, equal-time & two-time correlations."""
    n_tot, nq = shots.shape
    n_up_target = sum(int(b) for b in init_bits)
    pop_tot = shots.sum(axis=1)
    in_sec = pop_tot == n_up_target
    surv = float(np.mean(in_sec))

    fe_sz_0 = [sum(1 if init_bits[q] else 0 for q in range(5 * k, 5 * k + 5)) - 2.5 for k in range(4)]

    def _stats(arr: np.ndarray) -> dict:
        if len(arr) == 0:
            return {
                "n": 0,
                "fe_sz": [0.0] * 4,
                "fe_sz_se": [0.0] * 4,
                "sulfur_sz_sum": 0.0,
                "fe_sz_corr_equal_time": [[0.0] * 4 for _ in range(4)],
                "fe_sz_corr_two_time_t_0": [[0.0] * 4 for _ in range(4)],
                "fe_sz_corr_two_time_se": [[0.0] * 4 for _ in range(4)],
            }
        sz_fe = np.zeros((len(arr), 4), dtype=np.float64)
        for k in range(4):
            sz_fe[:, k] = arr[:, 5 * k : 5 * k + 5].sum(axis=1) - 2.5
        s_sum = float(np.mean(arr[:, 20:].sum(axis=1) - 0.5 * (nq - 20))) if nq > 20 else 0.0
        mean_sz = sz_fe.mean(axis=0)
        se_sz = sz_fe.std(axis=0, ddof=1) / math.sqrt(len(arr)) if len(arr) > 1 else np.zeros(4)
        corr_eq = (sz_fe.T @ sz_fe) / len(arr)
        # Exact Z-diagonal initial eigenstate => <Sz_A(t) Sz_B(0)> = s_B(0) * <Sz_A(t)>
        corr_2t = [[float(mean_sz[a] * fe_sz_0[b]) for b in range(4)] for a in range(4)]
        corr_2t_se = [[float(se_sz[a] * abs(fe_sz_0[b])) for b in range(4)] for a in range(4)]
        return {
            "n": int(len(arr)),
            "fe_sz": [round(float(x), 5) for x in mean_sz],
            "fe_sz_se": [round(float(x), 5) for x in se_sz],
            "sulfur_sz_sum": round(s_sum, 5),
            "fe_sz_corr_equal_time": [[round(float(v), 5) for v in row] for row in corr_eq],
            "fe_sz_corr_two_time_t_0": [[round(float(v), 5) for v in row] for row in corr_2t],
            "fe_sz_corr_two_time_se": [[round(float(v), 5) for v in row] for row in corr_2t_se],
        }

    return {
        "n_qubits": int(nq),
        "n_up_target": int(n_up_target),
        "fe_sz_initial": fe_sz_0,
        "total_shots": int(n_tot),
        "sz0_shots_kept": int(in_sec.sum()),
        "sz0_survival_frac": round(surv, 5),
        "raw": _stats(shots),
        "postselected_sz0": _stats(shots[in_sec]),
    }


def make_helios1_config(device: str, chi: int = 128, precision: int = 64):
    import qnexus as qnx
    from quantinuum_schemas.models import emulator_config as ec

    assert_allowed_device(device)
    if device == "Helios-1SC":
        cfg = qnx.models.HeliosConfig(system_name="Helios-1SC")
    elif device == "Helios-2SC":
        cfg = qnx.models.HeliosConfig(system_name="Helios-2SC")
    elif device == "Helios-1E":
        cfg = qnx.models.HeliosConfig(
            system_name="Helios-1E",
            emulator_config=qnx.models.HeliosEmulatorConfig(
                simulator=ec.MatrixProductStateSimulator(backend="auto", precision=precision, chi=chi),
                error_model=ec.QSystemErrorModel(),
                runtime=qnx.models.HeliosRuntime(),
            ),
        )
    else:
        raise RuntimeError(f"Unsupported device: {device}")
    assert_allowed_device(device, cfg)
    return cfg


def build_circuit_catalog(params_path: Path) -> tuple[list[dict], list[dict]]:
    """Build (quote_specs, emulator_specs) covering 20q..36q trajectories, n_steps {3,4,6}, and 32q/36q ablations."""
    quote_specs: list[dict] = []
    emu_specs: list[dict] = []

    for ns in (0, 4, 8, 12, 16):
        model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
        nq = model["n_qubits"]
        # Schedule points for Helios-1E noisy-emulator trajectory
        for t_val, n_st in ((0.8, 1), (1.6, 2), (2.5, 3), (4.0, 4)):
            key = f"tb_{nq}q_t{str(t_val).replace('.', 'p')}_s{n_st}"
            spec = {
                "key": key,
                "kind": "trajectory",
                "n_qubits": nq,
                "n_sulfur": ns,
                "t": t_val,
                "n_steps": n_st,
                "init_bits": model["init_bits"],
                "edges": model["edges"],
            }
            quote_specs.append(spec)
            emu_specs.append(spec)
        # Additional Helios-1SC exact HQC quotes for n_steps in {3, 4, 6} at t=2.5 and t=4.0
        for t_val, n_st in ((2.5, 4), (2.5, 6), (4.0, 6)):
            key = f"tb_{nq}q_t{str(t_val).replace('.', 'p')}_s{n_st}"
            quote_specs.append({
                "key": key,
                "kind": "trotter_quote",
                "n_qubits": nq,
                "n_sulfur": ns,
                "t": t_val,
                "n_steps": n_st,
                "init_bits": model["init_bits"],
                "edges": model["edges"],
            })

    # Bridging-sulfur pathway-ablation interventions at t=2.5, n_steps=3 on 32q and 36q (gate-count matched!)
    for ns in (12, 16):
        model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
        nq = model["n_qubits"]
        ab = design_bridging_s_ablation(model)
        for tag, edges in (("ablate_top4_mu3s", ab["edges_ablate_top4"]), ("control_weak4_s", ab["edges_ablate_weak4"])):
            spec = {
                "key": f"tb_{nq}q_t2p5_s3_{tag}",
                "kind": "bridging_s_ablation",
                "ablation_role": tag,
                "n_qubits": nq,
                "n_sulfur": ns,
                "t": 2.5,
                "n_steps": 3,
                "init_bits": model["init_bits"],
                "edges": edges,
                "ablation_meta": {
                    "top4_ablated_s_orbs": ab["top4_ablated_s_orbs"],
                    "weak4_ablated_s_orbs": ab["weak4_ablated_s_orbs"],
                    "top4_sum_abs_J": ab["top4_sum_abs_J"],
                    "weak4_sum_abs_J": ab["weak4_sum_abs_J"],
                    "n_edges_each": ab["n_edges_each"],
                },
            }
            quote_specs.append(spec)
            emu_specs.append(spec)

    return quote_specs, emu_specs


def save_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_quotes_stage(args, quote_specs: list[dict], out_dir: Path) -> int:
    import qnexus as qnx

    device = "Helios-1SC"
    cfg = make_helios1_config(device)
    assert_allowed_device(device, cfg)
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)

    manifest_path = out_dir / "helios1sc_quotes_manifest.json"
    blueprint_path = out_dir / "future_helios1_blueprint.json"
    circ_dir = out_dir / "blueprints_circuits"
    circ_dir.mkdir(parents=True, exist_ok=True)

    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {
            "schema": "track-b-helios1sc-quotes/1",
            "device": device,
            "real_hardware": False,
            "target_region": "us",
            "project": args.project,
            "quote_shots": args.shots,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "quotes": {},
        }
    )

    blueprint = {
        "schema": "track-b-future-helios1-blueprint/1",
        "note": "Turnkey future real Helios-1 replay blueprint (0 real HQC spent here; ready when credits return).",
        "target_system": "Helios-1 (FUTURE ONLY - NOT SUBMITTED)",
        "target_region": "us",
        "params_sha256": "113007e155401814ace8a9ac5757a1ea68fd8aec1a6a56638b113f7991720a52",
        "shots_per_point": args.shots,
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "circuits": {},
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    submitted: list[tuple[str, object, dict, dict]] = []

    for spec in quote_specs:
        key = spec["key"]
        if args.keys and key not in args.keys:
            continue
        circ = build_spin_ligand_circuit(spec["init_bits"], spec["edges"], spec["t"], spec["n_steps"])
        circ_dict_bytes = json.dumps(circ.to_dict(), sort_keys=True).encode("utf-8")
        circ_sha = sha256_bytes(circ_dict_bytes)
        circ_file = circ_dir / f"{key}.circuit.json"
        circ_file.write_bytes(circ_dict_bytes)

        bc, stats = compile_circuit_to_qir(circ, name=key)
        blueprint["circuits"][key] = {
            "kind": spec["kind"],
            "n_qubits": spec["n_qubits"],
            "n_sulfur": spec["n_sulfur"],
            "t": spec["t"],
            "n_steps": spec["n_steps"],
            "circuit_json": str(circ_file.relative_to(ROOT).as_posix()),
            "circuit_sha256": circ_sha,
            "qir_stats": stats,
        }
        if "ablation_meta" in spec:
            blueprint["circuits"][key]["ablation_role"] = spec["ablation_role"]
            blueprint["circuits"][key]["ablation_meta"] = spec["ablation_meta"]

        prev = manifest["quotes"].get(key)
        if prev and prev.get("status") == "COMPLETED" and prev.get("qir_sha256") == stats["qir_sha256"]:
            blueprint["circuits"][key]["helios1sc_exact_quote_hqc"] = prev["cost_hqc"]
            blueprint["circuits"][key]["recommended_max_cost_hqc"] = math.ceil(float(prev["cost_hqc"]) * 1.08)
            continue

        # Submit free Helios-1SC quote
        qir_name = f"{key}_{stats['qir_sha256'][:10]}"
        qir_ref = qnx.qir.upload(qir=bc, name=qir_name, project=project)
        job_name = f"quote_{key}_{ts}"
        job = qnx.start_execute_job(
            programs=[qir_ref],
            n_shots=[args.shots],
            n_qubits=[spec["n_qubits"]],
            backend_config=cfg,
            name=job_name,
            project=project,
            target_region="us",
        )
        manifest["quotes"][key] = {
            "key": key,
            "kind": spec["kind"],
            "n_qubits": spec["n_qubits"],
            "n_sulfur": spec["n_sulfur"],
            "t": spec["t"],
            "n_steps": spec["n_steps"],
            "shots": args.shots,
            "device": device,
            "real_hardware": False,
            "job_id": str(job.id),
            "submitted_utc": datetime.now(timezone.utc).isoformat(),
            "circuit_sha256": circ_sha,
            "qir_sha256": stats["qir_sha256"],
            "qir_stats": stats,
            "status": "SUBMITTED",
        }
        save_json_atomic(manifest_path, manifest)
        submitted.append((key, job, spec, stats))
        print(f"  [SC SUBMIT] {key:36s} | nq={spec['n_qubits']} rzz={stats['n_rzz']:4d} | job={job.id}", flush=True)

    # Wait for all submitted quotes
    for key, job, _spec, _stats in submitted:
        try:
            qnx.jobs.wait_for(job, timeout=args.timeout)
            st = qnx.jobs.status(job)
            manifest["quotes"][key]["status"] = str(st.status).split(".")[-1]
            manifest["quotes"][key]["completed_utc"] = datetime.now(timezone.utc).isoformat()
            if "COMPLETED" in str(st.status):
                cost = float(qnx.jobs.cost(job))
                manifest["quotes"][key]["cost_hqc"] = cost
                blueprint["circuits"][key]["helios1sc_exact_quote_hqc"] = cost
                blueprint["circuits"][key]["recommended_max_cost_hqc"] = math.ceil(cost * 1.08)
                print(f"  [SC DONE]   {key:36s} | exact_{args.shots}sh = {cost:.2f} HQC", flush=True)
            else:
                manifest["quotes"][key]["error_detail"] = str(getattr(st, "error_detail", None))
                print(f"  [SC WARN]   {key:36s} | status={st.status}", flush=True)
        except Exception as exc:
            manifest["quotes"][key]["wait_error"] = f"{type(exc).__name__}: {exc}"[:300]
            print(f"  [SC ERR]    {key:36s} | {exc}", flush=True)
        save_json_atomic(manifest_path, manifest)

    # Budget totals
    completed = [q for q in manifest["quotes"].values() if q.get("status") == "COMPLETED" and "cost_hqc" in q]
    blueprint["budget_summary"] = {
        "total_all_circuits_hqc": round(sum(float(q["cost_hqc"]) for q in completed), 2),
        "total_trajectory_20q_to_36q_hqc": round(
            sum(float(q["cost_hqc"]) for q in completed if q["kind"] == "trajectory"), 2
        ),
        "total_32q_36q_trajectory_and_ablation_hqc": round(
            sum(
                float(q["cost_hqc"])
                for q in completed
                if q["n_qubits"] >= 32 and q["kind"] in ("trajectory", "bridging_s_ablation")
            ),
            2,
        ),
        "n_circuits_quoted": len(completed),
    }
    manifest["updated_utc"] = datetime.now(timezone.utc).isoformat()
    save_json_atomic(manifest_path, manifest)
    save_json_atomic(blueprint_path, blueprint)
    print(f"\nSaved quotes -> {manifest_path}\nSaved blueprint -> {blueprint_path}", flush=True)
    print("Budget summary:", json.dumps(blueprint["budget_summary"], indent=2), flush=True)
    return 0


def run_emulate_stage(args, emu_specs: list[dict], out_dir: Path) -> int:
    import qnexus as qnx

    device = "Helios-1E"
    assert_allowed_device(device)
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)

    manifest_path = out_dir / "helios1e_campaign_manifest.json"
    shots_dir = out_dir / "helios1e_shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {
            "schema": "track-b-helios1e-campaign/1",
            "device": device,
            "real_hardware": False,
            "emulator_label": "Helios-1E noisy emulator (QSystemErrorModel, NOT real Helios-1 QPU)",
            "target_region": "us",
            "project": args.project,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "jobs": {},
        }
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    in_flight: list[tuple[str, object, dict]] = []

    for spec in emu_specs:
        key = spec["key"]
        if args.keys and key not in args.keys:
            continue
        if args.nq_filter and spec["n_qubits"] not in args.nq_filter:
            continue
        prev = manifest["jobs"].get(key)
        if prev and prev.get("status") == "COMPLETED" and prev.get("shots") == args.shots:
            npz_p = ROOT / prev.get("raw_shots_npz", "MISSING")
            if npz_p.exists():
                print(f"  [1E CACHED] {key}", flush=True)
                continue

        chi_use = args.chi
        cfg = make_helios1_config(device, chi=chi_use, precision=64)
        assert_allowed_device(device, cfg)

        circ = build_spin_ligand_circuit(spec["init_bits"], spec["edges"], spec["t"], spec["n_steps"])
        bc, stats = compile_circuit_to_qir(circ, name=key)

        if prev and prev.get("job_id") and prev.get("shots") == args.shots and args.harvest_only:
            job = qnx.jobs.get(id=prev["job_id"])
            in_flight.append((key, job, spec))
            continue
        if args.harvest_only:
            continue

        # Reuse existing in-flight job if present and matching
        if prev and prev.get("job_id") and prev.get("status") in ("SUBMITTED", "RUNNING", "QUEUED") and prev.get("shots") == args.shots:
            job = qnx.jobs.get(id=prev["job_id"])
            in_flight.append((key, job, spec))
            print(f"  [1E RESUME] {key:36s} | job={job.id}", flush=True)
            continue

        qir_name = f"{key}_{stats['qir_sha256'][:10]}"
        qir_ref = qnx.qir.upload(qir=bc, name=qir_name, project=project)
        job_name = f"emu1e_{key}_{args.shots}sh_chi{chi_use}_{ts}"
        job = qnx.start_execute_job(
            programs=[qir_ref],
            n_shots=[args.shots],
            n_qubits=[spec["n_qubits"]],
            max_cost=[args.max_cost],
            backend_config=cfg,
            name=job_name,
            project=project,
            target_region="us",
        )
        manifest["jobs"][key] = {
            "key": key,
            "kind": spec["kind"],
            "n_qubits": spec["n_qubits"],
            "n_sulfur": spec["n_sulfur"],
            "t": spec["t"],
            "n_steps": spec["n_steps"],
            "shots": args.shots,
            "chi": chi_use,
            "device": device,
            "real_hardware": False,
            "error_model": "QSystemErrorModel(alpha)",
            "job_id": str(job.id),
            "submitted_utc": datetime.now(timezone.utc).isoformat(),
            "qir_sha256": stats["qir_sha256"],
            "qir_stats": stats,
            "status": "SUBMITTED",
        }
        if "ablation_meta" in spec:
            manifest["jobs"][key]["ablation_role"] = spec["ablation_role"]
            manifest["jobs"][key]["ablation_meta"] = spec["ablation_meta"]
        save_json_atomic(manifest_path, manifest)
        in_flight.append((key, job, spec))
        print(
            f"  [1E SUBMIT] {key:36s} | nq={spec['n_qubits']} rzz={stats['n_rzz']:4d} chi={chi_use} | job={job.id}",
            flush=True,
        )

    # Harvest all in-flight jobs as they complete
    pending = list(in_flight)
    deadline = time.time() + args.timeout
    while pending and time.time() < deadline:
        still_pending = []
        for key, job, spec in pending:
            st = qnx.jobs.status(job)
            s_str = str(st.status).split(".")[-1]
            manifest["jobs"][key]["status"] = s_str
            if s_str == "COMPLETED":
                cost = None
                try:
                    cost = float(qnx.jobs.cost(job))
                except Exception:
                    pass
                raw_txt = qnx.jobs.results(job)[0].download_result().results
                raw_gz = shots_dir / f"{key}_{args.shots}sh_helios1e_raw.tsv.gz"
                with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                    gz.write(raw_txt)
                shots_arr, pmeta = parse_qir_strict_dedup(raw_txt, spec["n_qubits"], expected_shots=args.shots)
                npz_p = shots_dir / f"{key}_{args.shots}sh_helios1e_dedup.npz"
                np.savez_compressed(npz_p, shots=shots_arr)
                phys = analyze_nq_shots(shots_arr, spec["init_bits"])
                manifest["jobs"][key].update({
                    "completed_utc": datetime.now(timezone.utc).isoformat(),
                    "cost_hqc": cost,
                    "raw_tsv_gz": str(raw_gz.relative_to(ROOT).as_posix()),
                    "raw_tsv_gz_sha256": sha256_file(raw_gz),
                    "raw_shots_npz": str(npz_p.relative_to(ROOT).as_posix()),
                    "raw_shots_sha256": sha256_file(npz_p),
                    "parse_meta": pmeta,
                    "physics": phys,
                })
                save_json_atomic(manifest_path, manifest)
                print(
                    f"  [1E DONE]   {key:36s} | surv={phys['sz0_survival_frac']*100:5.1f}% "
                    f"({phys['sz0_shots_kept']}/{args.shots}) | dedup={pmeta['repeated_first_shots_dropped']} | "
                    f"Fe_Sz={phys['postselected_sz0']['fe_sz']} | cost={cost}",
                    flush=True,
                )
            elif s_str in ("ERROR", "CANCELLED", "FAILED"):
                manifest["jobs"][key]["error_detail"] = str(getattr(st, "error_detail", None))
                save_json_atomic(manifest_path, manifest)
                print(f"  [1E FAIL]   {key:36s} | {s_str} | {manifest['jobs'][key]['error_detail']}", flush=True)
            else:
                still_pending.append((key, job, spec))
        pending = still_pending
        if pending:
            print(f"  ... waiting on {len(pending)} Helios-1E jobs ({[k for k, _, _ in pending[:4]]}...)", flush=True)
            time.sleep(20)

    # Compute ablation contrasts if both legs completed
    contrasts = {}
    for nq in (32, 36):
        k_path = f"tb_{nq}q_t2p5_s3_ablate_top4_mu3s"
        k_ctrl = f"tb_{nq}q_t2p5_s3_control_weak4_s"
        jp = manifest["jobs"].get(k_path, {})
        jc = manifest["jobs"].get(k_ctrl, {})
        if jp.get("status") == "COMPLETED" and jc.get("status") == "COMPLETED":
            szp = np.array(jp["physics"]["postselected_sz0"]["fe_sz"])
            sep = np.array(jp["physics"]["postselected_sz0"]["fe_sz_se"])
            szc = np.array(jc["physics"]["postselected_sz0"]["fe_sz"])
            sec = np.array(jc["physics"]["postselected_sz0"]["fe_sz_se"])
            diff = szc - szp
            se_diff = np.sqrt(sep ** 2 + sec ** 2)
            z = np.where(se_diff > 0, np.abs(diff) / se_diff, 0.0)
            best_i = int(np.argmax(z))
            contrasts[f"{nq}q_bridging_s_ablation"] = {
                "t": 2.5,
                "n_steps": 3,
                "fe_sz_ablate_top4_ps": szp.tolist(),
                "fe_sz_control_weak4_ps": szc.tolist(),
                "ctrl_minus_top4": [round(float(x), 5) for x in diff],
                "contrast_se": [round(float(x), 5) for x in se_diff],
                "z_sigma": [round(float(x), 3) for x in z],
                "max_z_fe_idx": best_i,
                "max_z_sigma": round(float(z[best_i]), 3),
            }
    manifest["ablation_contrasts"] = contrasts
    manifest["updated_utc"] = datetime.now(timezone.utc).isoformat()
    save_json_atomic(manifest_path, manifest)
    if pending:
        print(f"WARNING: {len(pending)} jobs still pending at timeout.", flush=True)
    else:
        print(f"\nAll requested Helios-1E jobs harvested -> {manifest_path}", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["quotes", "emulate", "harvest"], required=True)
    ap.add_argument("--shots", type=int, default=500)
    ap.add_argument("--chi", type=int, default=128)
    ap.add_argument("--max-cost", type=float, default=1000.0)
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--keys", nargs="*", default=[])
    ap.add_argument("--nq-filter", nargs="*", type=int, default=[])
    ap.add_argument("--params-path", default=str(ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"))
    ap.add_argument("--out-dir", default=str(ROOT / "results/track_b_spin_dynamics"))
    args = ap.parse_args()

    args.harvest_only = args.stage == "harvest"
    err_id = verify_heisenberg_3zz_identity()
    print(f"[Self-Test] 3-ZZPhase Heisenberg unitary identity PASS (err={err_id:.2e})", flush=True)

    quote_specs, emu_specs = build_circuit_catalog(Path(args.params_path))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.stage == "quotes":
        return run_quotes_stage(args, quote_specs, out_dir)
    return run_emulate_stage(args, emu_specs, out_dir)


if __name__ == "__main__":
    raise SystemExit(main())
