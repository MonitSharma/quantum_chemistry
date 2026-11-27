"""Non-blocking submit & harvest manager for Milestone 3 72-qubit Helios-2E MPS chi-ladder + circuit suite.

STRICT SAFETY GUARD: Only `Helios-2E` emulator is permitted (enforced via `assert_safe_device`).
ZERO real QPU submissions (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`) are allowed.

Suite submitted asynchronously (no client-side wait_for timeout):
1. `frag4_sqdmrg_seed_72q` @ chi=32 ideal (already submitted as f86c8101...; tracked here!)
2. `frag4_sqdmrg_seed_72q` @ chi=64 ideal, 100 shots
3. `frag4_sqdmrg_seed_72q` @ chi=128 ideal, 100 shots
4. `frag4_sqdmrg_seed_72q` @ chi=64 noisy (`QSystemErrorModel`), 100 shots
5. `spin_adapted_qre_72q`  @ chi=64 ideal, 100 shots
6. `baseline_lucj_1layer`  @ chi=64 ideal, 100 shots (dequantized baseline per arXiv:2607.21337)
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
from build_helios_4fe4s_circuits import NORB, assert_safe_device, build_circuits  # noqa: E402
from run_helios_4fe4s_nexus import (  # noqa: E402
    analyze_samples,
    compile_to_qir_base_bitcode,
    parse_qir_result_tsv,
)


EXISTING_JOBS = {
    "frag4_chi32_ideal": {
        "circuit_name": "frag4_sqdmrg_seed_72q",
        "chi": 32,
        "noisy": False,
        "shots": 20,
        "job_id": "f86c8101-c4fa-4f3d-a25f-57c8f072316a",
    },
}

PLANNED_RUNS = [
    ("frag4_chi64_ideal",  "frag4_sqdmrg_seed_72q", 64,  False, 100, 120.0),
    ("frag4_chi128_ideal", "frag4_sqdmrg_seed_72q", 128, False, 100, 120.0),
    ("frag4_chi64_noisy",  "frag4_sqdmrg_seed_72q", 64,  True,  100, 120.0),
    ("qre_chi64_ideal",    "spin_adapted_qre_72q",  64,  False, 100, 120.0),
    ("lucj_chi64_ideal",   "baseline_lucj_1layer",  64,  False, 100, 100.0),
]


def load_built(params_npz: Path, scale: float = 0.35, max_2q: int = 180):
    z = np.load(params_npz, allow_pickle=True)
    h1 = np.asarray(z["h1"], dtype=np.float64)
    g2_mock = np.zeros((NORB, NORB, NORB, NORB), dtype=np.float64)
    kmat = np.asarray(z["kmat"], dtype=np.float64)
    jmat = np.asarray(z["jmat"], dtype=np.float64)
    for i in range(NORB):
        for j in range(NORB):
            g2_mock[i, i, j, j] = jmat[i, j]
            g2_mock[i, j, j, i] = kmat[i, j]
    labels = np.asarray(z["labels"], dtype=np.int64)
    return build_circuits(h1, g2_mock, labels, scale=scale, max_2q_budget=max_2q)


def cmd_submit(args) -> int:
    assert_safe_device("Helios-2E")
    import qnexus as qnx
    from qnexus.models import HeliosConfig, HeliosEmulatorConfig, HeliosRuntime
    from quantinuum_schemas.models import emulator_config as ec

    args.outdir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.outdir / "submitted_jobs.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {
            "device_name": "Helios-2E",
            "is_real_qpu": False,
            "zero_real_qpu_guard": "ENFORCED_ALLOWLIST_HELIOS_2SC_2E_ONLY",
            "params_npz": str(args.params_npz),
            "params_sha256": hashlib.sha256(args.params_npz.read_bytes()).hexdigest(),
            "jobs": {},
        }

    built = load_built(args.params_npz, scale=args.scale, max_2q=args.max_2q)
    proj = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(proj)

    # Register existing chi=32 probe if not already tracked
    for key, info_ex in EXISTING_JOBS.items():
        if key not in manifest["jobs"]:
            cinfo = built[info_ex["circuit_name"]]
            _, qmeta = compile_to_qir_base_bitcode(cinfo["circuit"])
            manifest["jobs"][key] = dict(
                **info_ex,
                raw_n_qubits=72,
                raw_circuit_sha256=cinfo["circuit_sha256"],
                fragments=cinfo["fragments"],
                occ_a_ref=cinfo["occ_a_ref"],
                occ_b_ref=cinfo["occ_b_ref"],
                **qmeta,
                submitted_utc=datetime.now(timezone.utc).isoformat(),
            )

    # Cache uploaded QIR refs per circuit_name so identical circuits upload once
    qir_cache = {}
    for key, cname, chi, noisy, shots, cap in PLANNED_RUNS:
        if key in manifest["jobs"] and manifest["jobs"][key].get("job_id"):
            print(f"[SKIP] {key} already submitted: {manifest['jobs'][key]['job_id']}", flush=True)
            continue
        cinfo = built[cname]
        if cname not in qir_cache:
            bitcode, qmeta = compile_to_qir_base_bitcode(cinfo["circuit"])
            qref = qnx.qir.upload(qir=bitcode, name=f"fe4s4_{cname}_qir_{int(time.time())}")
            qir_cache[cname] = (qref, qmeta)
        qref, qmeta = qir_cache[cname]

        sim_obj = ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=chi)
        err_obj = ec.QSystemErrorModel() if noisy else ec.NoErrorModel()
        cfg = HeliosConfig(
            system_name="Helios-2E",
            emulator_config=HeliosEmulatorConfig(
                simulator=sim_obj,
                error_model=err_obj,
                runtime=HeliosRuntime(),
            ),
        )
        job = qnx.start_execute_job(
            programs=[qref],
            n_shots=[shots],
            n_qubits=[2 * NORB],
            max_cost=[cap],
            backend_config=cfg,
            name=f"fe4s4_{key}_{int(time.time())}",
        )
        manifest["jobs"][key] = dict(
            circuit_name=cname,
            chi=chi,
            noisy=noisy,
            shots=shots,
            max_cost_cap=cap,
            job_id=str(job.id),
            qir_ref_id=str(qref.id),
            backend_config=cfg.model_dump(mode="json"),
            raw_n_qubits=72,
            raw_circuit_sha256=cinfo["circuit_sha256"],
            fragments=cinfo["fragments"],
            occ_a_ref=cinfo["occ_a_ref"],
            occ_b_ref=cinfo["occ_b_ref"],
            **qmeta,
            submitted_utc=datetime.now(timezone.utc).isoformat(),
        )
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"[SUBMITTED] {key} ({cname}, chi={chi}, noisy={noisy}, shots={shots}): job_id={job.id}", flush=True)

    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


def cmd_harvest(args) -> int:
    import qnexus as qnx

    manifest_path = args.outdir / "submitted_jobs.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    proj = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(proj)

    # Index all project jobs by ID
    all_jobs = {str(j.id): j for j in qnx.jobs.get_all(project=proj)}
    summary = {"harvested_utc": datetime.now(timezone.utc).isoformat(), "jobs": {}}

    n_done = 0
    for key, rec in manifest["jobs"].items():
        jid = rec["job_id"]
        jref = all_jobs.get(jid)
        if jref is None:
            print(f"[MISSING] {key}: {jid}", flush=True)
            continue
        st = qnx.jobs.status(jref)
        status_str = str(st.status)
        cost = getattr(st, "cost", None)
        entry = dict(
            circuit_name=rec["circuit_name"],
            chi=rec["chi"],
            noisy=rec["noisy"],
            shots_requested=rec["shots"],
            job_id=jid,
            status=status_str,
            nexus_cost_hqc=float(cost) if cost is not None else None,
        )
        if "COMPLETED" in status_str:
            n_done += 1
            sample_path = args.outdir / f"samples_{key}_Helios-2E.npz"
            raw_path = args.outdir / f"raw_{key}.tsv"
            if not sample_path.exists():
                res_list = qnx.jobs.results(jref)
                if res_list:
                    res_obj = res_list[0].download_result()
                    raw_txt = getattr(res_obj, "results", str(res_obj))
                    if isinstance(raw_txt, (list, tuple)):
                        raw_txt = "\n".join(str(x) for x in raw_txt)
                    raw_path.write_text(str(raw_txt), encoding="utf-8")
                    alphas, betas, cnts, parse_meta = parse_qir_result_tsv(res_obj, return_meta=True)
                    entry["parse_meta"] = parse_meta
                    np.savez_compressed(
                        sample_path,
                        alphas=alphas, betas=betas, counts=cnts,
                        occ_a_ref=np.array(rec["occ_a_ref"], dtype=np.int64),
                        occ_b_ref=np.array(rec["occ_b_ref"], dtype=np.int64),
                        fragments=np.array(rec["fragments"], dtype=np.int64),
                    )
            elif raw_path.exists():
                _, _, _, parse_meta = parse_qir_result_tsv(raw_path.read_text(encoding="utf-8"), return_meta=True)
                entry["parse_meta"] = parse_meta
            if sample_path.exists():
                z = np.load(sample_path)
                diag = analyze_samples(
                    z["alphas"], z["betas"], z["counts"],
                    rec["occ_a_ref"], rec["occ_b_ref"], rec["fragments"],
                )
                entry["samples_file"] = str(sample_path)
                entry["sample_diagnostics"] = diag
                print(
                    f"[DONE] {key}: hqc={entry['nexus_cost_hqc']} shots={diag['total_shots']}/{rec['shots']} "
                    f"in_sector={diag['joint_in_sector_frac']:.3f} "
                    f"uniq_a/b={diag.get('unique_alpha_in_sector', 0)}/{diag.get('unique_beta_in_sector', 0)}",
                    flush=True,
                )
        else:
            print(f"[{status_str}] {key}: hqc={entry['nexus_cost_hqc']} id={jid}", flush=True)
        summary["jobs"][key] = entry

    summary["n_total"] = len(manifest["jobs"])
    summary["n_completed"] = n_done
    (args.outdir / "helios_2e_harvest.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["submit", "harvest"])
    ap.add_argument("--params-npz", type=Path, default=Path("results/fe4s4_swarm/p2b_circuit_params.npz"))
    ap.add_argument("--outdir", type=Path, default=Path("results/fe4s4_swarm/helios_2e_m3"))
    ap.add_argument("--project", default="qat-fe4s4-swarm-m3")
    ap.add_argument("--scale", type=float, default=0.35)
    ap.add_argument("--max-2q", type=int, default=180)
    args = ap.parse_args()
    return cmd_submit(args) if args.action == "submit" else cmd_harvest(args)


if __name__ == "__main__":
    raise SystemExit(main())
