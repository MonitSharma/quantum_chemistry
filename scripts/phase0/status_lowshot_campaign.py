"""Read-only campaign status; a PID alone is never reported as evidence of live work."""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    state = json.loads((out / "status.json").read_text())
    pid = state.get("pid")
    try:
        command = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode()
        live = "run_lowshot_campaign.py" in command and str(out) in command
    except FileNotFoundError:
        live = False
    jobs = state.get("jobs", [])
    result = dict(status=state["status"], controller_alive=live, pid=pid, current_job=state.get("current_job"),
                  jobs_completed=sum(j.get("exit_code") == 0 for j in jobs), jobs_recorded=len(jobs),
                  updated_at=state.get("updated_at"), next_step=state.get("next_step"),
                  error=state.get("error"), hqc_spent=state.get("hqc_spent", 0), latest_jobs=jobs[-3:])
    print(json.dumps(result, indent=2))
    if jobs:
        log = Path(jobs[-1]["log"])
        if log.exists():
            with log.open() as stream:
                from collections import deque
                print("".join(deque(stream, maxlen=8)))


if __name__ == "__main__":
    main()
