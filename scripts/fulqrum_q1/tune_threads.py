#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.fulqrum_bridge.bridge import build_fulqrum_operator, load_frozen_problem, nested_arm_a_space
from chemistry.fulqrum_bridge.benchmark import _initial_vector, _solve_fulqrum, atomic_json, environment_record

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5000)
    ap.add_argument("--out", type=Path, default=ROOT / "results/fulqrum_q1_2fe2s")
    args = ap.parse_args()
    out = args.out.resolve()
    problem = load_frozen_problem(ROOT)
    t0 = time.perf_counter()
    fop, qop = build_fulqrum_operator(problem)
    op_build_s = time.perf_counter() - t0
    dets = nested_arm_a_space(problem, args.k)
    v0 = _initial_vector(problem, args.k)
    t0 = time.perf_counter()
    solved = _solve_fulqrum(qop, dets, problem, v0, backend="matrix_free")
    total_s = time.perf_counter() - t0
    if args.k == 1000:
        ref = json.loads((out / "validation.json").read_text())["k1000_reproduction"]["existing"]["energy_Eh"]
    else:
        ref = json.loads((out / "scaling" / f"k{args.k}.json").read_text())["existing"]["energy_Eh"]
    result = {k: v for k, v in solved.items() if k != "coefficients"}
    result.update({
        "status": "PASS" if abs(solved["energy_Eh"] - ref) <= 1e-9 and solved["residual_norm_Eh"] <= 2e-8 else "PARITY_FAILURE",
        "K": args.k,
        "core_count_configured": int(os.environ.get("OMP_NUM_THREADS", "1")),
        "fulqrum_operator_build_seconds": op_build_s,
        "total_fulqrum_run_seconds": total_s + op_build_s,
        "reference_energy_Eh": ref,
        "energy_difference_Eh": solved["energy_Eh"] - ref,
        "fermionic_operator_terms": int(fop.size()),
        "qubit_operator_terms": int(qop.size()),
        "thread_and_numa_environment": environment_record(),
    })
    path = out / "performance" / f"threads_{result['core_count_configured']}_k{args.k}.json"
    atomic_json(path, result)
    print(json.dumps({"status": result["status"], "K": args.k, "threads": result["core_count_configured"], "energy": result["energy_Eh"], "eig_seconds": result["eigensolve_seconds"], "peak_rss_bytes": result["peak_rss_bytes"], "path": str(path)}, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
