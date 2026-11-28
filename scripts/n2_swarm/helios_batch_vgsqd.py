"""Parallel batch submission & harvesting of 56-qubit N2 Helios-2E jobs (chi ladder + VGSQD anchors).

STRICT EMULATOR-ONLY POLICY: ONLY `Helios-2E` / `Helios-2SC`. ZERO real QPU submissions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from n2_helios_runner import (  # noqa: E402
    assert_emulator_only,
    circuit_to_helios_qir_bitcode,
    decode_n2_bitstrings,
    parse_helios_qir_tsv,
)
from run_helios_vgsqd_campaign import build_circuits_from_spec  # noqa: E402


def submit_one(qnx, circ, *, name: str, chi: int, noisy: bool, n_shots: int, max_cost: int, group: str, geom: str, ansatz: str) -> dict:
    from pytket.qasm import circuit_to_qasm_str

    device_name = "Helios-2E"
    assert_emulator_only(device_name)
    error_model = qnx.models.QSystemErrorModel(seed=None) if noisy else qnx.models.NoErrorModel(seed=None)
    sim = qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=int(chi), seed=None)
    emu_cfg = qnx.models.HeliosEmulatorConfig(
        simulator=sim,
        error_model=error_model,
        runtime=qnx.models.HeliosRuntime(seed=None),
    )
    config = qnx.models.HeliosConfig(system_name=device_name, emulator_config=emu_cfg)
    assert_emulator_only(config.system_name)

    qasm_raw = circuit_to_qasm_str(circ, maxwidth=max(64, circ.n_qubits))
    raw_sha = hashlib.sha256(qasm_raw.encode("utf-8")).hexdigest()
    bitcode, rebased_circ, _ = circuit_to_helios_qir_bitcode(circ)
    qir_sha = hashlib.sha256(bitcode).hexdigest()
    qir_ref = qnx.qir.upload(qir=bitcode, name=f"{name}_qir")
    exec_ref = qnx.start_execute_job(
        programs=[qir_ref],
        name=f"{name}_exec",
        n_shots=[int(n_shots)],
        n_qubits=[int(rebased_circ.n_qubits)],
        max_cost=[int(max_cost)],
        backend_config=config,
    )
    print(f"SUBMITTED {name} -> job_id={exec_ref.id} (chi={chi}, noisy={noisy}, shots={n_shots}, 2q={rebased_circ.n_2qb_gates()})", flush=True)
    return {
        "name": name,
        "group": group,
        "geometry": geom,
        "ansatz": ansatz,
        "system_name": device_name,
        "qpu_submitted": False,
        "mps_chi": int(chi),
        "noisy_simulation": bool(noisy),
        "n_shots_requested": int(n_shots),
        "max_cost_cap": int(max_cost),
        "execute_job_id": str(exec_ref.id),
        "backend_config": json.loads(config.model_dump_json()),
        "raw_circuit": {
            "n_qubits": circ.n_qubits,
            "n_gates": circ.n_gates,
            "n_2q_gates": circ.n_2qb_gates(),
            "depth": circ.depth(),
            "qasm_sha256": raw_sha,
        },
        "rebased_circuit": {
            "n_qubits": rebased_circ.n_qubits,
            "n_gates": rebased_circ.n_gates,
            "n_2q_gates": rebased_circ.n_2qb_gates(),
            "depth": rebased_circ.depth(),
            "qir_bitcode_sha256": qir_sha,
        },
        "submitted_utc": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["submit", "harvest"], required=True)
    ap.add_argument("--specs-json", default="results/n2_swarm/vgsqd_prep/n2_deployable_qre_specs.json")
    ap.add_argument("--out-dir", default="results/n2_swarm/helios_vgsqd")
    ap.add_argument("--existing-chi32-id", default="4ab06c12-4621-4df1-8f4d-205f4b7a6b3c")
    ap.add_argument("--anchor-shots", type=int, default=150)
    ap.add_argument("--chi-shots", type=int, default=100)
    args = ap.parse_args()

    import qnexus as qnx

    project = qnx.projects.get_or_create(name="n2-swarm-helios2e")
    qnx.context.set_active_project(project)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "BATCH_JOB_MANIFEST.json"

    if args.mode == "submit":
        specs = json.loads(Path(args.specs_json).read_text(encoding="utf-8"))
        jobs = []
        # Record already-queued chi=32 job
        if args.existing_chi32_id:
            g200 = specs["geometries"]["2.00A"]
            qre200, _ = build_circuits_from_spec(g200, n_pair_doubles=8, n_open_doubles=3, n_lucj_pairs=8)
            from pytket.qasm import circuit_to_qasm_str

            bitcode, reb, _ = circuit_to_helios_qir_bitcode(qre200)
            jobs.append({
                "name": "n2_2-00_qre_chi32_noiseless",
                "group": "chi_ladder",
                "geometry": "2.00A",
                "ansatz": "spin_adapted_qre",
                "system_name": "Helios-2E",
                "qpu_submitted": False,
                "mps_chi": 32,
                "noisy_simulation": False,
                "n_shots_requested": args.chi_shots,
                "max_cost_cap": 200,
                "execute_job_id": args.existing_chi32_id,
                "rebased_circuit": {
                    "n_qubits": reb.n_qubits,
                    "n_gates": reb.n_gates,
                    "n_2q_gates": reb.n_2qb_gates(),
                    "depth": reb.depth(),
                    "qir_bitcode_sha256": hashlib.sha256(bitcode).hexdigest(),
                },
            })

        # Submit remaining 3 chi-ladder jobs on 2.00A
        g200 = specs["geometries"]["2.00A"]
        qre200, _ = build_circuits_from_spec(g200, n_pair_doubles=8, n_open_doubles=3, n_lucj_pairs=8)
        for chi_val, noisy, label in (
            (64, False, "n2_2-00_qre_chi64_noiseless"),
            (128, False, "n2_2-00_qre_chi128_noiseless"),
            (64, True, "n2_2-00_qre_chi64_noisy"),
        ):
            jobs.append(submit_one(
                qnx, qre200, name=label, chi=chi_val, noisy=noisy,
                n_shots=args.chi_shots, max_cost=200, group="chi_ladder", geom="2.00A", ansatz="spin_adapted_qre",
            ))

        # Submit 4 anchor geometries x (Spin-Adapted QRE + 1-layer LUCJ baseline) at chi=64 noiseless
        for tag in ("1-10", "1-50", "2-00", "3-00"):
            R = float(tag.replace("-", "."))
            geom_key = f"{R:.2f}A"
            qre_c, lucj_c = build_circuits_from_spec(
                specs["geometries"][geom_key], n_pair_doubles=8, n_open_doubles=3, n_lucj_pairs=8
            )
            jobs.append(submit_one(
                qnx, qre_c, name=f"n2_qre_r0_{tag}", chi=64, noisy=False,
                n_shots=args.anchor_shots, max_cost=200, group="anchors", geom=geom_key, ansatz="spin_adapted_qre",
            ))
            jobs.append(submit_one(
                qnx, lucj_c, name=f"n2_lucj_r0_{tag}", chi=64, noisy=False,
                n_shots=args.anchor_shots, max_cost=200, group="anchors", geom=geom_key, ansatz="lucj_1layer_baseline",
            ))

        manifest = {
            "schema_version": 1,
            "submitted_utc": datetime.now(timezone.utc).isoformat(),
            "project_name": "n2-swarm-helios2e",
            "qpu_submitted": False,
            "n_jobs": len(jobs),
            "jobs": jobs,
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"Batch manifest written: {manifest_path} ({len(jobs)} Helios-2E jobs)", flush=True)
        return 0

    # mode == harvest
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    n_done = 0
    total_hqc = 0.0
    for rec in manifest["jobs"]:
        jref = qnx.jobs.get(id=rec["execute_job_id"])
        st = qnx.jobs.status(jref)
        status_str = str(st.status)
        cost = getattr(st, "cost", None)
        rec["job_status"] = status_str
        rec["job_cost_hqc"] = float(cost) if isinstance(cost, (int, float)) else None
        if "COMPLETED" in status_str:
            n_done += 1
            if isinstance(cost, (int, float)):
                total_hqc += float(cost)
            sub_dir = out_dir / rec["group"]
            sub_dir.mkdir(parents=True, exist_ok=True)
            npz_path = sub_dir / f"{rec['name']}_samples.npz"
            receipt_path = sub_dir / f"{rec['name']}_receipt.json"
            if not npz_path.exists():
                raw_res = qnx.jobs.results(jref)[0].download_result()
                shots = parse_helios_qir_tsv(raw_res, n_qubits=56)
                dec = decode_n2_bitstrings(shots, norb=28, n_alpha=7, n_beta=7)
                np.savez_compressed(
                    npz_path,
                    alpha=dec["alpha"],
                    beta=dec["beta"],
                    n_shots=np.int64(dec["total_shots"]),
                    system_name=str(rec["system_name"]),
                    mps_chi=np.int64(rec["mps_chi"]),
                    noisy_simulation=np.bool_(rec["noisy_simulation"]),
                )
                rec["shot_stats"] = {
                    "total_shots": dec["total_shots"],
                    "valid_shots": dec["valid_shots"],
                    "retention_rate": dec["retention_rate"],
                    "distinct_valid": dec["distinct_valid"],
                }
                rec["samples_npz"] = str(npz_path.relative_to(out_dir)).replace("\\", "/")
                rec["samples_sha256"] = hashlib.sha256(npz_path.read_bytes()).hexdigest()
                receipt_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
            print(
                f"  DONE {rec['name']:28s} hqc={rec['job_cost_hqc']} stats={rec.get('shot_stats')}",
                flush=True,
            )
        else:
            print(f"  WAIT {rec['name']:28s} status={status_str} cost={cost}", flush=True)

    manifest["harvested_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["completed_count"] = n_done
    manifest["total_hqc_completed"] = round(total_hqc, 3)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nHarvest summary: {n_done}/{len(manifest['jobs'])} COMPLETED, total_hqc={total_hqc:.2f}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
