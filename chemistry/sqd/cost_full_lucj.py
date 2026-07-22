"""Query Helios-1SC for the native cost of full 72-qubit LUCJ circuits.

This is a free cost-estimation/compilation workflow; it does not execute on an
emulator or quantum processor.  The full-system CCSD calculation is not needed
because cost depends on circuit structure.  Deterministic nonzero placeholder
amplitudes select the same S/D1 interaction structures used by the campaign.

Run from the repository root after the environment preflight::

    python chemistry/sqd/cost_full_lucj.py
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from lucj import build_lucj
from lucj_to_guppy import build_lucj_hugr


PROJECT = "mettleq-chem-sqd"
DEFAULT_OUT = os.path.join(
    os.path.dirname(__file__), "..", "..", "results", "lucj_helios_cost.json"
)
SPECS = {
    "S-r1": ("S", 1),
    "D1-r1": ("D1", 1),
    "D1-r2": ("D1", 2),
}


def placeholder_amplitudes(seed: int = 0):
    rng = np.random.default_rng(seed)
    # 4Fe-4S (54e, 36o): 27 occupied and 9 virtual spatial orbitals.
    t1 = rng.normal(0.0, 0.01, (27, 9))
    t2 = rng.normal(0.0, 0.01, (27, 27, 9, 9))
    return t1, t2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+", choices=SPECS, default=list(SPECS))
    parser.add_argument("--out", default=DEFAULT_OUT)
    args = parser.parse_args()

    import qnexus as qnx

    project = qnx.projects.get_or_create(name=PROJECT)
    t1, t2 = placeholder_amplitudes()
    report = {}

    for label in args.variants:
        variant, n_reps = SPECS[label]
        print(f"Building {label} (72 qubits)...", flush=True)
        operator, pairs = build_lucj(
            t1, t2, 36, n_reps=n_reps, variant=variant
        )
        package, n_qubits, n2q_prefusion, _ = build_lucj_hugr(
            operator, 36, (27, 27)
        )
        pairs_aa, pairs_ab = pairs
        print(
            f"Uploading {label}: {n2q_prefusion} pre-fusion CX, "
            f"{len(pairs_aa)} aa + {len(pairs_ab)} ab screened pairs...",
            flush=True,
        )
        ref = qnx.hugr.upload(
            hugr_package=package,
            name=f"lucj-72q-{label.lower()}",
            project=project,
        )
        # Two points distinguish the fixed job overhead from marginal shot cost.
        estimates = qnx.hugr.cost_confidence(
            programs=[ref, ref], n_shots=[1, 100], project=project
        )
        cost_1, confidence_1 = estimates[0]
        cost_100, confidence_100 = estimates[1]
        per_shot = (cost_100 - cost_1) / 99.0
        overhead = cost_1 - per_shot
        report[label] = {
            "variant": variant,
            "n_reps": n_reps,
            "n_qubits": n_qubits,
            "screened_pairs_aa": len(pairs_aa),
            "screened_pairs_ab": len(pairs_ab),
            "screened_pairs_total": len(pairs_aa) + len(pairs_ab),
            "n2q_prefusion": n2q_prefusion,
            "cost_1_shot_hqc": cost_1,
            "cost_100_shots_hqc": cost_100,
            "confidence_1_shot": confidence_1,
            "confidence_100_shots": confidence_100,
            "fixed_overhead_hqc": overhead,
            "marginal_hqc_per_shot": per_shot,
            "shots_per_2400_hqc": math.floor((2400.0 - overhead) / per_shot),
            "shots_per_5000_hqc": math.floor((5000.0 - overhead) / per_shot),
            "shots_per_7000_hqc": math.floor((7000.0 - overhead) / per_shot),
        }
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w") as f:
            json.dump(report, f, indent=2)
        print(json.dumps({label: report[label]}, indent=2), flush=True)

    print(f"Wrote {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
