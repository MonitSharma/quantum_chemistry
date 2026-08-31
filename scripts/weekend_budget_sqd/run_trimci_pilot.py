"""Bounded TrimCI/COO pilot runner with explicit provenance output."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import trimci


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--n-dets", type=int, required=True)
    parser.add_argument("--effort", type=float, default=0.25)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--orbopt", action="store_true")
    args = parser.parse_args()
    start = time.time()
    # The convenience API can create a much larger hidden initial pool than
    # the requested final budget. Keep campaign pilots explicitly bounded.
    config = trimci.Config(
        enable_phase1=False,
        enable_phase2=False,
        num_runs=1,
        n_cpu_workers=1,
        orbopt=args.orbopt,
        orbopt_cycles=1,
        max_dets_phase0=args.n_dets,
        threshold=0.01,
        seed=1234,
        work_dir=str(args.work_dir),
        phase0_overrides={
            "initial_dets_dict": {"reference": 1, "random": [1, max(1, args.n_dets)]},
            "initial_pool_size": max(20, args.n_dets),
            "pool_core_ratio": 4,
            "num_groups": 4,
            "max_rounds": 2,
            "first_cycle_keep_size": min(5, args.n_dets),
            "max_final_dets": args.n_dets,
            "num_runs": 1,
            "orbital_optimization": args.orbopt,
        },
    )
    result = trimci.ground_state(str(args.fcidump), n_dets=args.n_dets, effort=args.effort, work_dir=str(args.work_dir), config=config)
    payload = {
        "schema_version": 1,
        "method": "TrimCI_upstream",
        "trimci_version": getattr(trimci, "__version__", "unknown"),
        "fcidump": str(args.fcidump),
        "fcidump_sha256": sha256(args.fcidump),
        "requested_n_dets": args.n_dets,
        "effort": args.effort,
        "orbital_optimization": args.orbopt,
        "energy": getattr(result, "energy", None),
        "variational_energy": getattr(result, "variational_energy", None),
        "reported_n_dets": getattr(result, "n_dets", None),
        "result_fields": sorted(vars(result).keys()) if hasattr(result, "__dict__") else [],
        "wall_time_s": time.time() - start,
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
