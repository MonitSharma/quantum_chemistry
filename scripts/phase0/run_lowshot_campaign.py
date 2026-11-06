"""Detached, bounded classical campaign. No quantum-provider API is imported.

Run under nohup. Each child has a dedicated log, recorded PID, command and exit code.
Successful cases are resumable; failed cases are retained and require a new campaign directory.
"""
import argparse
import fcntl
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.spinsafe.workflow import write_json
from chemistry.teacher.package import sha256_file


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-record", required=True)
    ap.add_argument("--hamiltonian-metadata", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--max-determinants", type=int, default=250_000)
    ap.add_argument("--max-rss-gib", type=float, default=70)
    ap.add_argument("--job-timeout-s", type=float, default=3600)
    ap.add_argument("--max-hours", type=float, default=12)
    ap.add_argument("--baseline-bonds", default="500,1000")
    ap.add_argument("--baseline-seeds", default="7,19")
    ap.add_argument("--census-only", action="store_true", help="freeze samples and count spaces without running chemistry solves")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lock = open(out / "campaign.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    state_path = out / "status.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else dict(jobs=[], args=vars(a))
    pinned = {str(p.relative_to(ROOT)): sha256_file(p) for base in (ROOT / "scripts/phase0", ROOT / "chemistry/spinsafe", ROOT / "chemistry/teacher")
              for p in sorted(base.glob("*.py"))}
    if state.get("source_hashes") not in (None, pinned):
        raise ValueError("campaign source changed; use a new output directory")
    if state["args"] != vars(a):
        raise ValueError("resume arguments changed")
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                              capture_output=True)
    state.update(status="running", source_hashes=pinned, pid=os.getpid(),
                 commit=revision.stdout.strip() if revision.returncode == 0 else None,
                 started_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), hqc_spent=0)
    (out / "controller.pid").write_text(str(os.getpid()) + "\n")
    deadline = time.monotonic() + a.max_hours * 3600

    def save():
        state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        write_json(str(state_path), state)

    def run(name, script, args, capacity_ok=False):
        old = next((j for j in state["jobs"] if j["name"] == name), None)
        if old:
            if old.get("exit_code") == 0 or capacity_ok and old.get("exit_code") == 3:
                return old["exit_code"]
            raise RuntimeError(f"preserved failed/interrupted job {name}; use a new campaign directory")
        if time.monotonic() >= deadline:
            raise RuntimeError("campaign time budget exhausted")
        for relative, digest in pinned.items():
            if sha256_file(ROOT / relative) != digest:
                raise RuntimeError("source changed while campaign was running")
        command = [sys.executable, str(ROOT / "scripts/phase0" / script), *map(str, args)]
        log = out / "logs" / (name + ".log")
        log.parent.mkdir(exist_ok=True)
        job = dict(name=name, command=command, log=str(log), started_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        state["jobs"].append(job)
        state["current_job"] = name
        with open(log, "w") as stream:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stream,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            job["pid"] = child.pid
            save()
            started = time.monotonic()
            while child.poll() is None:
                reason = None
                if time.monotonic() - started > a.job_timeout_s or time.monotonic() >= deadline:
                    reason = "time_limit"
                try:
                    lines = Path(f"/proc/{child.pid}/status").read_text().splitlines()
                    rss = next(int(x.split()[1]) / 2**20 for x in lines if x.startswith("VmRSS:"))
                    job["peak_observed_rss_gib"] = max(job.get("peak_observed_rss_gib", 0), rss)
                    if rss > a.max_rss_gib:
                        reason = "memory_limit"
                except (FileNotFoundError, StopIteration):
                    pass
                if reason:
                    job["resource_gate"] = reason
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(5)
            job.update(exit_code=child.wait(), wall_s=time.monotonic() - started)
            save()
        if job["exit_code"] != 0 and not (capacity_ok and job["exit_code"] == 3):
            raise RuntimeError(f"{name} failed; see {log}")
        return job["exit_code"]

    save()
    try:
        prep = out / "prepared"
        run("prepare", "prepare_lowshot.py", ["--source-record", a.source_record,
            "--hamiltonian-metadata", a.hamiltonian_metadata, "--out", prep,
            "--max-determinants", a.max_determinants])
        census = json.loads((prep / "census.json").read_text())
        if a.census_only:
            state.update(status="census_complete", next_step="review dimensions before launching solves")
            save()
            return
        meta = json.loads((prep / "teacher.json").read_text())
        for seed in map(int, a.baseline_seeds.split(",")):
            for bond in map(int, a.baseline_bonds.split(",")):
                name = f"dmrg_M{bond}_seed{seed}"
                args = [meta["fcidump"], "--basis", meta["source"], "--bond-dim", bond,
                        "--seed", seed, "--threads", a.threads, "--out", out / name]
                run(name, "dmrg_reference.py", args)
                run(name + "_replay", "dmrg_reference.py", args + ["--replay"])
        # Freeze the partition choice from capacity counts only, before looking at energies.
        feasible = [name for name in census["partitions"] if all(row["fragments"][name]["within_cap"] for row in census["cases"])]
        state["partition_capacity_gate"] = dict(passed=bool(feasible), feasible=feasible)
        save()
        if not feasible:
            # A product too large for this exact pilot requires a new projected-MPS implementation.
            state.update(status="stopped_at_fragment_capacity_gate", next_step="projected MPS backend required; no circuit training or paid jobs")
            save()
            return
        partition = min(feasible, key=lambda name: sum(r["fragments"][name]["sector_dimension"] for r in census["cases"]))
        state["selected_partition"] = partition
        save()
        for row in census["cases"]:
            tag = f"shots{row['shots']}_seed{row['seed']}"
            target = row["fragments"][partition]["sector_dimension"]
            for method in ("sampled", "fragment", "expand"):
                run(tag + "_" + method, "reconstruction_case.py", ["--teacher", prep / "teacher.json",
                    "--sample", row["sample"], "--method", method,
                    "--fragments", json.dumps(census["partitions"][partition]),
                    "--max-determinants", target, "--out", out / "cases" / (tag + "_" + method)], capacity_ok=True)
        state.update(status="classical_reconstruction_complete", next_step="review resource/energy gates before circuit training")
    except Exception as exc:
        state.update(status="stopped_at_gate", error=str(exc))
        save()
        raise
    finally:
        state["current_job"] = None
        save()


if __name__ == "__main__":
    main()
