"""Prepare and explicitly launch a bounded, detached N2 M2500 refinement.

Preparation and replay calibration never launch production. Source checkpoints
are copied, byte-checked, and preserved. Run --launch only after preparation.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.validate.dmrg import atomic_write_json, run_dmrg, stable_hash

PYTHON = sys.executable
SCRIPT = Path(__file__).resolve()
SOURCE = ROOT / "results/n2_phase2/production/corrective_campaign_20260929"
CHECKS = ("checkpoint_load", "hamiltonian_identity", "sector_identity",
          "ordering_identity", "expectation_evaluation")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024**2), b""):
            h.update(b)
    return h.hexdigest()


def environment(threads):
    return dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
                OMP_DYNAMIC="FALSE", OMP_PROC_BIND="close", OMP_PLACES="cores")


def source_check(tag):
    cert = json.loads((SOURCE / f"CERTIFICATE_{tag}.json").read_text())
    path = Path(cert["source_result"])
    if digest(path) != cert["source_result_sha256"]:
        raise RuntimeError("Source result changed since certification")
    meta = json.loads(path.read_text())
    if digest(meta["fcidump_path"]) != meta["fcidump_sha256"]:
        raise RuntimeError("Hamiltonian hash mismatch")
    report = cert["replay_report"]
    if not report["energy_match"] or any(report[k] != "PASS" for k in CHECKS):
        raise RuntimeError("Source does not pass independent replay")
    for record in cert["retained_files"]:
        if digest(record["path"]) != record["sha256"]:
            raise RuntimeError("Source tensor changed: " + record["path"])
    return path, meta, cert


def clone(path, target, threads):
    """Create an explicitly derived restart, preserving original metadata bytes."""
    meta = json.loads(Path(path).read_text())
    target.mkdir(parents=True, exist_ok=False)
    shutil.copy2(path, target / "source_result.json")
    scratch = Path(meta["scratch"])
    if any(p.is_symlink() for p in scratch.rglob("*")):
        raise RuntimeError("Symlink in source scratch")
    shutil.copytree(scratch, target / "scratch")
    records = []
    for p in sorted(scratch.rglob("*")):
        if p.is_file():
            copied = target / "scratch" / p.relative_to(scratch)
            sha = digest(p)
            if digest(copied) != sha:
                raise RuntimeError("Checkpoint copy differs")
            records.append({"relative_path": str(p.relative_to(scratch)),
                            "bytes": p.stat().st_size, "sha256": sha})
    manifest = {"source_result": str(path), "source_sha256": digest(path),
                "source_threads": meta["n_threads"], "restart_threads": threads,
                "source_run_id": meta["run_id"], "files": records,
                "note": "Inherited stages retain source measurements; new runtime paths and thread count belong to this derived restart."}
    atomic_write_json(target / "CLONE_MANIFEST.json", manifest)
    meta.update(scratch=str(target / "scratch"), n_threads=threads,
                run_id=f"{meta['instance']}-refinement-{time.time_ns()}",
                status="prepared", converged=False, optimization_converged=False,
                final_variational_energy=None, energy_match=None,
                replayed_checkpoint_energy=None, replay_tolerance_eh=None,
                persisted_checkpoint_path=str(target / "result.json"),
                mps_location=f"{target / 'scratch'}::{meta['mps_tag']}",
                git_sha=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                environment={k: v for k, v in environment(threads).items() if k.startswith(("OMP_", "MKL_", "OPENBLAS_", "VECLIB_"))})
    meta["analysis_files"] = {"warm_start_manifest": str(target / "CLONE_MANIFEST.json")}
    meta["warnings"].append("Derived restart: original source_result.json and byte-checked source tensors are preserved independently.")
    atomic_write_json(target / "result.json", meta)
    return meta


def replay(directory, cores, nodes, threads, out_name):
    out = directory / out_name
    cmd = ["numactl", "--all", f"--physcpubind={cores}", f"--interleave={nodes}",
           PYTHON, str(ROOT / "chemistry/validate/run_n2_analysis.py"),
           "--results-dir", str(directory), "--replay-only", "--stack-memory-gb", "32",
           "--out-dir", str(out)]
    t = time.monotonic()
    with (directory / f"{out_name}.log").open("w") as log:
        subprocess.run(cmd, env=environment(threads), stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=1800, cwd=ROOT)
    report = json.loads((out / "REPLAY_REPORT.json").read_text())
    if not report["energy_match"] or any(report[k] != "PASS" for k in CHECKS):
        raise RuntimeError("Independent restart replay failed")
    return {"seconds": time.monotonic() - t, "threads": threads, "cores": cores,
            "nodes": nodes, "report": report}


def resources(plan):
    import psutil
    usage = psutil.cpu_percent(interval=2, percpu=True)
    result = {"utc": now(), "available_gib": psutil.virtual_memory().available / 2**30,
              "scheduler_commands": {k: shutil.which(k) for k in ("squeue", "sbatch", "qstat")},
              "nodes": {}, "processes": subprocess.check_output(
                  ["ps", "-eo", "pid,user,pcpu,rss,args", "--sort=-pcpu"], text=True).splitlines()[:25]}
    for node in range(4):
        lines = Path(f"/sys/devices/system/node/node{node}/meminfo").read_text().splitlines()
        free = next(float(s.split()[-2]) / 1024**2 for s in lines if "MemFree:" in s)
        # Count activity on either SMT sibling as contention on that physical
        # core. Production itself uses only one sibling per core.
        busy = sum(max(usage[c], usage[c+72])
                   for c in range(node*18, (node+1)*18)) / 18
        result["nodes"][str(node)] = {"free_gib": free, "cpu_percent": busy}
        if busy > 20:
            raise RuntimeError(f"Node {node} is busy; resource allocation must be reconsidered")
    for job in plan["jobs"].values():
        free = sum(result["nodes"][n]["free_gib"] for n in job["nodes"].split(","))
        if free < job["rss_cap_gib"] + 25:
            raise RuntimeError("Insufficient memory on assigned NUMA nodes")
    if result["available_gib"] < sum(j["rss_cap_gib"] for j in plan["jobs"].values()) + 50:
        raise RuntimeError("Insufficient system memory")
    return result


def prepare(campaign):
    campaign.mkdir(parents=True, exist_ok=False)
    plan = {"prepared_utc": now(), "state": "preparing", "target_M": 2500,
            "schedule": [250, 500, 1000, 1500, 2000, 2500],
            "maximum_sweeps": 24, "minimum_sweeps": 6, "zero_noise_sweeps": 8,
            "energy_tolerance_eh": 1e-8, "final_davidson_threshold": 1e-9,
            "stack_memory_gb": 32, "runtime_hours_cap": 18,
            "source_root": str(ROOT), "jobs": {}}
    for tag, nodes, cores in [("0p90", "0,1", "0-35"), ("3p00", "2,3", "36-71")]:
        path, meta, cert = source_check(tag)
        atomic_write_json(campaign / f"SOURCE_CERTIFICATE_{tag}.json", cert)
        forecast = json.loads((SOURCE / "CAMPAIGN_STATUS.json").read_text())["jobs"]["0.90" if tag == "0p90" else "3.00"]["observed_peak_rss_gib"] * (2500/2000)**2 * 1.2
        if forecast >= 180:
            raise RuntimeError("Forecast exceeds new resource envelope")
        plan["jobs"][tag] = {"source_result": str(path), "source_energy_eh": cert["replay_report"]["replayed_checkpoint_energy"],
                              "hci_reference_eh": cert["hci_reference_eh"], "directory": str(campaign / tag),
                              "threads": 36, "cores": cores, "nodes": nodes,
                              "rss_cap_gib": 180, "forecast_gib": forecast}
    atomic_write_json(campaign / "RESOURCE_CHECK.json", resources(plan))
    # Time identical retained-state contractions on isolated copies. This is a
    # replay benchmark, not proof of full sweep scaling.
    timings = []
    path = Path(plan["jobs"]["0p90"]["source_result"])
    for threads, cores in [(18, "0-17"), (36, "0-35")]:
        directory = campaign / f"calibration_t{threads}"
        clone(path, directory, threads)
        timings.append(replay(directory, cores, "0,1", threads, "replay"))
    speedup = timings[0]["seconds"] / timings[1]["seconds"]
    # Require a material speedup before doubling cores. Larger memory domain
    # remains necessary even if 18 cores are preferred.
    threads = 36 if speedup >= 1.15 else 18
    atomic_write_json(campaign / "THREAD_CALIBRATION.json", {"measurements": timings,
                      "speedup_36_vs_18": speedup, "selected_threads": threads,
                      "limitation": "Replay contractions; full-sweep speedup remains unmeasured."})
    for tag, job in plan["jobs"].items():
        job["threads"] = threads
        if threads == 18:
            job["cores"] = "0-17" if tag == "0p90" else "36-53"
        clone(Path(job["source_result"]), Path(job["directory"]), threads)
        job["restart_replay"] = replay(Path(job["directory"]), job["cores"], job["nodes"], threads, "source_replay")
        job["restart_result_sha256"] = digest(Path(job["directory"]) / "result.json")
        source_check(tag)
    plan["source_sha256"] = {str(p.relative_to(ROOT)): digest(p) for p in
        [SCRIPT, ROOT / "chemistry/validate/dmrg.py", ROOT / "chemistry/validate/run_n2_analysis.py"]}
    plan["state"] = "prepared_not_launched"
    atomic_write_json(campaign / "PLAN.json", plan)
    print(json.dumps({"state": plan["state"], "selected_threads": threads,
                      "speedup": speedup, "jobs": plan["jobs"]}, indent=2))


def worker(campaign, tag):
    plan = json.loads((campaign / "PLAN.json").read_text())
    job = plan["jobs"][tag]
    directory = Path(job["directory"])
    meta = json.loads((directory / "result.json").read_text())
    result = run_dmrg(meta["fcidump_path"], meta["instance"], plan["schedule"],
        n_threads=job["threads"], scratch=directory / "scratch", checkpoint_path=directory / "result.json",
        minimum_sweeps=plan["minimum_sweeps"], maximum_sweeps=plan["maximum_sweeps"],
        zero_noise_sweeps=plan["zero_noise_sweeps"], energy_tolerance=plan["energy_tolerance_eh"],
        final_davidson_threshold=plan["final_davidson_threshold"], stack_mem_gb=plan["stack_memory_gb"],
        max_peak_rss_gib_before_next_stage=job["rss_cap_gib"], experiment_profile_sha256=stable_hash(plan),
        skip_if_complete=False, require_resume=True, iprint=1)
    if result.error_message or result.completed_bond_dimensions != plan["schedule"]:
        raise RuntimeError("Refinement failed or did not complete M2500")
    verified = replay(directory, job["cores"], job["nodes"], job["threads"], "retained_checkpoint_replay")
    result.replayed_checkpoint_energy = verified["report"]["replayed_checkpoint_energy"]
    result.energy_match = True
    result.replay_tolerance_eh = 1e-8
    result.analysis_files["retained_checkpoint_replay"] = str(directory / "retained_checkpoint_replay/REPLAY_REPORT.json")
    result.save(directory / "result.json")
    atomic_write_json(directory / "FINAL_SUMMARY.json", {"verified": True, "optimization_converged": result.converged,
        "representation_converged": False, "energy_eh": result.replayed_checkpoint_energy,
        "gain_from_source_microha": (job["source_energy_eh"]-result.replayed_checkpoint_energy)*1e6,
        "above_hci_microha": (result.replayed_checkpoint_energy-job["hci_reference_eh"])*1e6})


def preflight(campaign):
    plan = json.loads((campaign / "PLAN.json").read_text())
    if (campaign / "CAMPAIGN_STATUS.json").exists():
        raise RuntimeError("Campaign already launched; no automatic relaunch")
    for name, sha in plan["source_sha256"].items():
        if digest(ROOT / name) != sha:
            raise RuntimeError("Prepared source changed: " + name)
    for job in plan["jobs"].values():
        directory = Path(job["directory"])
        if digest(directory / "result.json") != job["restart_result_sha256"]:
            raise RuntimeError("Prepared restart metadata changed")
        manifest = json.loads((directory / "CLONE_MANIFEST.json").read_text())
        for item in manifest["files"]:
            if digest(directory / "scratch" / item["relative_path"]) != item["sha256"]:
                raise RuntimeError("Prepared restart tensors changed")
    for tag in plan["jobs"]:
        source_check(tag)
    atomic_write_json(campaign / "LAUNCH_RESOURCE_CHECK.json", resources(plan))
    return plan


def controller(campaign):
    import psutil
    import fcntl
    lock = (campaign / ".launch.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    plan = preflight(campaign)
    state = {"phase": "running", "started_utc": now(), "jobs": {}}
    children = {}
    handles = []
    def stop(proc):
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    try:
        for tag, job in plan["jobs"].items():
            source_check(tag)
            cmd = ["nohup", "numactl", f"--physcpubind={job['cores']}", f"--interleave={job['nodes']}",
                   PYTHON, "-u", str(SCRIPT), "--campaign", str(campaign), "--worker", tag]
            log = (campaign / f"{tag}.log").open("ab")
            handles.append(log)
            proc = subprocess.Popen(cmd, cwd=ROOT, env=environment(job["threads"]), stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            children[tag] = proc
            (campaign / f"{tag}.pid").write_text(str(proc.pid) + "\n")
            state["jobs"][tag] = {"pid": proc.pid, "command": cmd, "log": str(campaign / f"{tag}.log"), "peak_rss_gib": 0}
        started = time.monotonic()
        while any(p.poll() is None for p in children.values()):
            for tag, proc in children.items():
                if proc.poll() is not None:
                    state["jobs"][tag]["exit_code"] = proc.returncode
                    continue
                try:
                    parent = psutil.Process(proc.pid)
                    rss = sum(p.memory_info().rss for p in [parent]+parent.children(recursive=True) if p.is_running())/2**30
                except psutil.NoSuchProcess:
                    continue
                record = state["jobs"][tag]
                record["peak_rss_gib"] = max(record["peak_rss_gib"], rss)
                if rss >= plan["jobs"][tag]["rss_cap_gib"] or time.monotonic()-started > plan["runtime_hours_cap"]*3600:
                    record["stop_reason"] = "memory or 18-hour runtime guard"
                    stop(proc)
            state["updated_utc"] = now()
            atomic_write_json(campaign / "CAMPAIGN_STATUS.json", state)
            time.sleep(15)
        for tag, proc in children.items():
            state["jobs"][tag]["exit_code"] = proc.returncode
        state["phase"] = "finished"
    except BaseException:
        for proc in children.values():
            stop(proc)
        state["phase"] = "controller_failed"
        raise
    finally:
        state["updated_utc"] = now()
        atomic_write_json(campaign / "CAMPAIGN_STATUS.json", state)
        for log in handles:
            log.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--campaign", type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--worker", choices=("0p90", "3p00"))
    mode.add_argument("--controller", action="store_true")
    mode.add_argument("--launch", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = p.parse_args()
    campaign = args.campaign.resolve()
    if not campaign.is_relative_to(ROOT / "results/n2_phase2/production"):
        raise ValueError("Campaign must be inside N2 production results")
    if args.prepare:
        prepare(campaign)
    elif args.worker:
        worker(campaign, args.worker)
    elif args.controller:
        controller(campaign)
    elif args.check:
        preflight(campaign)
        print("Prepared source, tensors, Hamiltonians, and current resource gates: PASS")
    else:
        if (campaign / "controller.pid").exists():
            raise RuntimeError("Existing controller PID record; inspect rather than relaunch")
        with (campaign / "controller.log").open("ab") as log:
            proc = subprocess.Popen(["nohup", PYTHON, "-u", str(SCRIPT), "--campaign", str(campaign), "--controller"],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        (campaign / "controller.pid").write_text(str(proc.pid) + "\n")
        print("Controller PID", proc.pid)


if __name__ == "__main__":
    main()
