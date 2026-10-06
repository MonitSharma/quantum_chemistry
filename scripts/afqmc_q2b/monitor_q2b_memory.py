#!/usr/bin/env python3
"""Sample concurrent RSS for MPI worker processes in one Q2b run."""
from __future__ import annotations
import argparse
import os
import time
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--interval", type=float, default=2.0)
    a = ap.parse_args()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    seen = False
    empty = 0
    with a.output.open("w") as out:
        out.write("epoch_seconds,process_count,aggregate_rss_bytes,per_rank_rss_bytes\n")
        while empty < 3:
            values = []
            for entry in os.scandir("/proc"):
                if not entry.name.isdigit():
                    continue
                pid = int(entry.name)
                if pid == os.getpid():
                    continue
                try:
                    cmd = Path(entry.path, "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="ignore")
                    if a.pattern not in cmd or "mpiexec" in cmd:
                        continue
                    rss_kb = 0
                    for line in Path(entry.path, "status").read_text().splitlines():
                        if line.startswith("VmRSS:"):
                            rss_kb = int(line.split()[1]); break
                    values.append(rss_kb * 1024)
                except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
                    continue
            if values:
                seen = True; empty = 0
                out.write(f"{time.time():.3f},{len(values)},{sum(values)},{';'.join(map(str, values))}\n")
                out.flush()
            elif seen:
                empty += 1
            time.sleep(a.interval)

if __name__ == "__main__":
    main()
