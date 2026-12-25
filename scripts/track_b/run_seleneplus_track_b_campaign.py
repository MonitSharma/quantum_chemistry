"""Track B: SelenePlus Noisy-Emulator Campaign (20q-36q + 32q/36q Bridging-S Ablations).

STRICT SAFETY & LABELING GUARDRAILS:
  - Uses ONLY `qnx.models.SelenePlusConfig` (`HeliosRuntime + QSystemErrorModel`, 0 real HQC).
  - Unconditionally blocks real QPUs (`Helios-1`, `Helios-2`, `H2-*`) AND frozen US `Helios-1E`.
  - Records exact `backend_config` dump, Nexus job IDs, UTC timestamps, exact HQC cost,
    shot counts, raw verbatim `.tsv.gz`, decoded `.npz`, and SHA-256 digests.
  - Explicitly labels all outputs as `SelenePlus noisy emulator (NOT Helios-1E, NOT real Helios-1)`.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "results").exists():
    ROOT = Path("/home/hclau/quantum_chemistry_main")
for _cand in (Path(__file__).resolve().parent, ROOT / "scripts/track_b"):
    if _cand.exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from run_helios1_track_b_campaign import (  # noqa: E402
    DEFAULT_PROJECT,
    analyze_nq_shots,
    build_circuit_catalog,
    build_spin_ligand_circuit,
    compile_circuit_to_qir,
    parse_qir_strict_dedup,
    save_json_atomic,
    sha256_file,
    verify_heisenberg_3zz_identity,
)

FORBIDDEN_SYSTEMS = frozenset({"Helios-1", "Helios-2", "H2-1", "H2-2", "Helios-1E"})


def make_seleneplus_config(n_qubits: int, chi: int = 128, precision: int = 64, error_model_kind: str = "qsystem"):
    import qnexus as qnx
    from quantinuum_schemas.models import emulator_config as ec

    sim = ec.MatrixProductStateSimulator(backend="auto", precision=precision, chi=chi)
    rt = ec.HeliosRuntime()
    if error_model_kind == "qsystem":
        em = ec.QSystemErrorModel()
    elif error_model_kind == "ideal":
        em = ec.NoErrorModel()
    else:
        raise ValueError(f"Unsupported error_model_kind: {error_model_kind}")

    cfg = qnx.models.SelenePlusConfig(
        n_qubits=int(n_qubits),
        simulator=sim,
        runtime=rt,
        error_model=em,
    )
    assert type(cfg).__name__ == "SelenePlusConfig", f"Unexpected config type: {type(cfg)}"
    sname = getattr(cfg, "system_name", None)
    assert sname not in FORBIDDEN_SYSTEMS, f"SAFETY BLOCK: forbidden system_name={sname!r}"
    if hasattr(cfg, "targets_hardware_device") and cfg.targets_hardware_device():
        raise RuntimeError("SAFETY BLOCK: SelenePlusConfig reported targets_hardware_device()==True")
    return cfg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=int, default=500)
    ap.add_argument("--chi", type=int, default=128)
    ap.add_argument("--precision", type=int, default=64)
    ap.add_argument("--error-model", choices=["qsystem", "ideal"], default="qsystem")
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--nq-filter", nargs="*", type=int, default=[])
    ap.add_argument("--keys", nargs="*", default=[])
    ap.add_argument("--harvest-only", action="store_true")
    ap.add_argument("--manifest-name", default="seleneplus_campaign_manifest.json")
    ap.add_argument("--params-path", default=str(ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"))
    ap.add_argument("--out-dir", default=str(ROOT / "results/track_b_spin_dynamics"))
    args = ap.parse_args()

    err_id = verify_heisenberg_3zz_identity()
    print(f"[Self-Test] 3-ZZPhase Heisenberg unitary identity PASS (err={err_id:.2e})", flush=True)

    import qnexus as qnx

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)

    _quote_specs, emu_specs = build_circuit_catalog(Path(args.params_path))
    out_dir = Path(args.out_dir)
    shots_dir = out_dir / "seleneplus_shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / args.manifest_name

    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {
            "schema": "track-b-seleneplus-campaign/1",
            "backend_config_type": "SelenePlusConfig",
            "device": "SelenePlus",
            "real_hardware": False,
            "is_helios1e": False,
            "emulator_label": (
                f"SelenePlus noisy emulator (HeliosRuntime + {args.error_model}, "
                "NOT Helios-1E and NOT real Helios-1 QPU)"
            ),
            "project": args.project,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "jobs": {},
        }
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    in_flight = []

    for spec in emu_specs:
        key = spec["key"]
        if args.keys and key not in args.keys:
            continue
        if args.nq_filter and spec["n_qubits"] not in args.nq_filter:
            continue
        prev = manifest["jobs"].get(key)
        if prev and prev.get("status") == "COMPLETED" and prev.get("shots") == args.shots and prev.get("error_model_kind") == args.error_model:
            if (ROOT / prev.get("raw_shots_npz", "MISSING")).exists():
                print(f"  [SP CACHED] {key}", flush=True)
                continue

        if prev and prev.get("job_id") and prev.get("shots") == args.shots and prev.get("status") in ("SUBMITTED", "RUNNING", "QUEUED"):
            job = qnx.jobs.get(id=prev["job_id"])
            in_flight.append((key, job, spec))
            print(f"  [SP RESUME] {key:36s} | job={job.id}", flush=True)
            continue
        if args.harvest_only:
            continue

        cfg = make_seleneplus_config(spec["n_qubits"], chi=args.chi, precision=args.precision, error_model_kind=args.error_model)
        circ = build_spin_ligand_circuit(spec["init_bits"], spec["edges"], spec["t"], spec["n_steps"])
        bc, stats = compile_circuit_to_qir(circ, name=key)
        qir_ref = qnx.qir.upload(qir=bc, name=f"sp_{key}_{stats['qir_sha256'][:10]}", project=project)
        job_name = f"seleneplus_{key}_{args.shots}sh_chi{args.chi}_{args.error_model}_{ts}"
        job = qnx.start_execute_job(
            programs=[qir_ref],
            n_shots=[args.shots],
            n_qubits=[spec["n_qubits"]],
            backend_config=cfg,
            name=job_name,
            project=project,
        )
        manifest["jobs"][key] = {
            "key": key,
            "kind": spec["kind"],
            "n_qubits": spec["n_qubits"],
            "n_sulfur": spec["n_sulfur"],
            "t": spec["t"],
            "n_steps": spec["n_steps"],
            "shots": args.shots,
            "chi": args.chi,
            "precision": args.precision,
            "error_model_kind": args.error_model,
            "backend_config_type": "SelenePlusConfig",
            "backend_config_dump": cfg.model_dump(mode="json"),
            "device": "SelenePlus",
            "real_hardware": False,
            "is_helios1e": False,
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
            f"  [SP SUBMIT] {key:36s} | nq={spec['n_qubits']} rzz={stats['n_rzz']:4d} chi={args.chi} | job={job.id}",
            flush=True,
        )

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
                raw_gz = shots_dir / f"{key}_{args.shots}sh_seleneplus_{args.error_model}_raw.tsv.gz"
                with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
                    gz.write(raw_txt)
                shots_arr, pmeta = parse_qir_strict_dedup(raw_txt, spec["n_qubits"], expected_shots=args.shots)
                npz_p = shots_dir / f"{key}_{args.shots}sh_seleneplus_{args.error_model}_dedup.npz"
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
                    f"  [SP DONE]   {key:36s} | surv={phys['sz0_survival_frac']*100:5.1f}% "
                    f"({phys['sz0_shots_kept']}/{args.shots}) | dedup={pmeta['repeated_first_shots_dropped']} | "
                    f"Fe_Sz={phys['postselected_sz0']['fe_sz']} | cost={cost}",
                    flush=True,
                )
            elif s_str in ("ERROR", "CANCELLED", "FAILED"):
                manifest["jobs"][key]["error_detail"] = str(getattr(st, "error_detail", None))
                save_json_atomic(manifest_path, manifest)
                print(f"  [SP FAIL]   {key:36s} | {s_str} | {manifest['jobs'][key]['error_detail']}", flush=True)
            else:
                still_pending.append((key, job, spec))
        pending = still_pending
        if pending:
            print(f"  ... waiting on {len(pending)} SelenePlus jobs ({[k for k, _, _ in pending[:4]]}...)", flush=True)
            time.sleep(20)

    # Compute ablation contrasts if both arms completed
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
