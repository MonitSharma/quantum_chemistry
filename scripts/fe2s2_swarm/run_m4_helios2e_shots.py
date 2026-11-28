"""Run the Milestone 4 Spin-Adapted QRE circuit suite on Quantinuum Helios-2E.

Executes ONLY on Helios-2SC (syntax/cost check) and Helios-2E (MPS emulator, NoErrorModel +
QSystemErrorModel) at the verified converged MPS bond dimension `chi` from Milestone 2.
ZERO real QPU submissions permitted.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.fe2s2_swarm.helios2e_runner import (
    pytket_to_clean_qir_bitcode,
    qasm2_to_pytket,
    run_helios2e_job,
    run_helios2sc_syntax_check,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite-dir", required=True, help="Directory with *.qasm files")
    ap.add_argument("--circuits", default="ucj_L2,ucj_L3,sqdrift_t0p8,sqdrift_t1p6,control_lucj_L1")
    ap.add_argument("--project", default="fe2s2-swarm-helios2e-calib")
    ap.add_argument("--chi", type=int, default=128)
    ap.add_argument("--shots", type=int, default=250)
    ap.add_argument("--max-cost-per-job", type=float, default=150.0)
    ap.add_argument("--seed", type=int, default=77)
    ap.add_argument("--out-json", default="results/fe2s2_swarm/m4_helios2e_shots_receipt.json")
    ap.add_argument("--out-npz", default="results/fe2s2_swarm/m4_helios2e_shots.npz")
    args = ap.parse_args()

    import qnexus as qnx

    suite_dir = Path(args.suite_dir)
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)

    circuits = [c.strip() for c in args.circuits.split(",") if c.strip()]
    saved = {}
    records = {}
    total_hqc = 0.0
    total_shots = 0

    # Collect combined QRE pools (noiseless and noisy) as well as per-circuit shots
    qre_noiseless_pool = []
    qre_noisy_pool = []

    from scripts.fe2s2_swarm.helios2e_runner import make_helios2e_config, parse_qir_labeled_results

    # Step 1: Upload QIR + free Helios-2SC syntax check + submit ALL Helios-2E jobs IN PARALLEL
    pending = []
    for cname in circuits:
        qasm_path = suite_dir / f"{cname}.qasm"
        circ = qasm2_to_pytket(qasm_path.read_text(encoding="utf-8"))
        nq = circ.n_qubits
        qir_bc, _, qir_stats = pytket_to_clean_qir_bitcode(circ, name=f"fe2s2_{cname}")
        qir_ref = qnx.qir.upload(qir=qir_bc, name=f"fe2s2_m4_{cname}_{int(time.time())}", project=project)

        sc = run_helios2sc_syntax_check(qir_ref, nq, project, name=f"m4_{cname}_2sc")
        print(f"[{cname}] Helios-2SC OK: 2q={qir_stats['n_2qb_gates']} cost10={sc['cost_10_shots']}", flush=True)

        records[cname] = {"qir_ref_id": str(qir_ref.id), "qir_stats": qir_stats, "helios2sc": sc, "jobs": {}}
        for mode, noisy in [("noiseless", False), ("qsystem_noisy", True)]:
            cfg = make_helios2e_config(chi=args.chi, precision=64, noisy=noisy, error_model_name="alpha")
            t_sub = time.time()
            job = qnx.start_execute_job(
                programs=[qir_ref],
                n_shots=[args.shots],
                n_qubits=[nq],
                max_cost=[args.max_cost_per_job],
                backend_config=cfg,
                name=f"m4_{cname}_{mode}_chi{args.chi}",
                project=project,
            )
            print(f"  Submitted m4_{cname}_{mode}: {job.id}", flush=True)
            pending.append((cname, mode, noisy, nq, cfg, job, t_sub))

    # Step 2: Collect all completed jobs
    for cname, mode, noisy, nq, cfg, job, t_sub in pending:
        qnx.jobs.wait_for(job)
        st = qnx.jobs.status(job)
        res_obj = qnx.jobs.results(job)[0].download_result()
        shots = parse_qir_labeled_results(res_obj.results, nq)
        meta = {
            "job_id": str(job.id),
            "status": str(st.status),
            "cost_hqc": float(st.cost) if st.cost is not None else None,
            "wall_s": time.time() - t_sub,
            "n_shots_requested": int(args.shots),
            "n_shots_received": int(len(shots)),
            "chi": args.chi,
            "precision": 64,
            "noisy": noisy,
            "config_dump": cfg.model_dump(mode="json"),
        }
        key = f"{cname}__{mode}"
        saved[key] = shots
        records[cname]["jobs"][mode] = meta
        if meta["cost_hqc"] is not None:
            total_hqc += float(meta["cost_hqc"])
        total_shots += int(meta["n_shots_received"])
        if cname != "control_lucj_L1":
            if noisy:
                qre_noisy_pool.append(shots)
            else:
                qre_noiseless_pool.append(shots)
        print(
            f"  [DONE] {key:32s} received={len(shots)} cost={meta['cost_hqc']} wall={meta['wall_s']:.1f}s",
            flush=True,
        )

    if qre_noiseless_pool:
        saved["QRE_ENSEMBLE__noiseless"] = np.concatenate(qre_noiseless_pool, axis=0)
    if qre_noisy_pool:
        saved["QRE_ENSEMBLE__qsystem_noisy"] = np.concatenate(qre_noisy_pool, axis=0)

    out_npz = Path(args.out_npz)
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_npz, **saved)

    receipt = {
        "schema": "fe2s2-m4-helios2e-shots/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "project": {"name": args.project, "id": str(project.id)},
        "chi": args.chi,
        "shots_per_circuit": args.shots,
        "circuits": records,
        "shots_npz": str(out_npz),
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "emulator_system": "Helios-2E",
            "total_emulator_shots": total_shots,
            "total_emulator_hqc": total_hqc,
        },
    }
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8")
    print("Wrote", out_json)


if __name__ == "__main__":
    main()
