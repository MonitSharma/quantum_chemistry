#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.fulqrum_bridge.benchmark import (
    run_backend_comparison,
    run_performance_point,
    run_scaling,
    run_validation,
)


def main():
    p = argparse.ArgumentParser(description="Frozen 2Fe-2S Fulqrum Q1 benchmark")
    p.add_argument("--phase", choices=("validate", "scale", "backends", "performance"), required=True)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--out", type=Path, default=ROOT / "results/fulqrum_q1_2fe2s")
    p.add_argument("--sizes", type=int, nargs="+", default=[1000, 2000, 5000, 10000])
    p.add_argument("--k", type=int, default=2000)
    args = p.parse_args()
    start = time.perf_counter()
    print(f"Q1 phase={args.phase} start={time.strftime('%Y-%m-%dT%H:%M:%S%z')} out={args.out}", flush=True)
    if args.phase == "validate":
        result = run_validation(args.root, args.out)
    elif args.phase == "scale":
        result = run_scaling(args.root, args.out, args.sizes)
    elif args.phase == "backends":
        result = run_backend_comparison(args.root, args.out, args.k)
    else:
        result = run_performance_point(args.root, args.out, args.k)
    if isinstance(result, list):
        print(json.dumps([{"K": x.get("K"), "status": x.get("status")} for x in result]), flush=True)
    else:
        print(json.dumps({"status": result.get("status", "COMPLETE"), "K": result.get("K"), "seconds": time.perf_counter()-start}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
