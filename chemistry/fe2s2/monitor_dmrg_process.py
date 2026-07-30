"""Independent RSS/scratch monitor for an already-running DMRG process."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import psutil


def directory_bytes(root: Path) -> int:
    total = 0
    if root.exists():
        for path in root.rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                pass
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()
    process = psutil.Process(args.pid)
    started = time.time()
    peak_rss = 0
    peak_vms = 0
    peak_scratch = 0
    samples = 0
    last_rss = 0
    last_vms = 0
    while True:
        try:
            memory = process.memory_info()
            last_rss = int(memory.rss)
            last_vms = int(memory.vms)
            peak_rss = max(peak_rss, last_rss)
            peak_vms = max(peak_vms, last_vms)
            peak_scratch = max(peak_scratch, directory_bytes(args.scratch))
            samples += 1
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            break
        time.sleep(max(args.interval, 0.1))
    payload = {
        "pid": args.pid,
        "started_unix": started,
        "finished_unix": time.time(),
        "samples": samples,
        "interval_seconds": args.interval,
        "peak_rss_bytes_from_monitor_start": peak_rss,
        "peak_vms_bytes_from_monitor_start": peak_vms,
        "peak_scratch_bytes_from_monitor_start": peak_scratch,
        "last_rss_bytes": last_rss,
        "last_vms_bytes": last_vms,
        "scope_note": (
            "Independent monitor started during the M=500 stage because the "
            "driver's in-process psutil counter did not include block2 native allocations."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(args.output)


if __name__ == "__main__":
    main()
