"""Prepare and validate the 56-qubit N2 SQD sampling circuit for Helios.

This is a preflight, not an energy calculation.  It needs only the benchmark
sector, N2 CAS(14e,28o), and therefore can run before the DMRG reference is
finished or the FCIDUMPs are copied to this machine.

The circuit is a deliberately cheap baseline:

    Hartree-Fock |7 alpha, 7 beta> + number-preserving brick-wall Givens hops

It is useful for establishing Helios syntax, native cost, and shot budgets.  Its
random angles are not yet chemistry-optimised, so passing this preflight does
not make it the final scientific ansatz.

Examples, from the repository root:

    .venv-qtm/bin/python chemistry/sqd/run_n2_helios.py --local-only
    .venv-qtm/bin/python chemistry/sqd/run_n2_helios.py --depths 1,2,4

The second command uploads HUGR packages, obtains Helios-1SC cost estimates, and
executes one free syntax-check job per circuit.  It never targets Helios-1E or
Helios-1.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from guppy_ansatz import brickwork_pairs, build_hugr, generate_source


NORB = 28
NELEC = (7, 7)
NQUBITS = 2 * NORB
PROJECT = "mettleq-chem-sqd"
DEVICE = "Helios-1SC"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "results" / "n2_helios_preflight.json"


def parse_int_csv(value: str) -> list[int]:
    try:
        values = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not values or any(value < 1 for value in values):
        raise argparse.ArgumentTypeError("provide positive comma-separated integers")
    if len(values) != len(set(values)):
        raise argparse.ArgumentTypeError("values must be unique")
    return values


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def git_metadata() -> dict[str, Any]:
    def run(*args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        ).stdout.strip()

    return {
        "commit": run("rev-parse", "HEAD") or None,
        "branch": run("rev-parse", "--abbrev-ref", "HEAD") or None,
        "dirty": bool(run("status", "--porcelain")),
    }


def validate_hop_decomposition() -> float:
    """Numerically verify that the emitted two-qubit hop preserves Hamming weight."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator

    theta = 0.173
    circuit = QuantumCircuit(2)
    circuit.cx(0, 1)
    circuit.ry(theta, 0)
    circuit.cx(1, 0)
    circuit.ry(-theta, 0)
    circuit.cx(1, 0)
    circuit.cx(0, 1)
    unitary = np.asarray(Operator(circuit).data)

    weights = np.asarray([0, 1, 1, 2])
    forbidden = weights[:, None] != weights[None, :]
    return float(np.max(np.abs(unitary[forbidden])))


def local_validation(depth: int, seed: int) -> dict[str, Any]:
    pairs = brickwork_pairs(NORB, depth)
    source, n_parameters, n_qubits = generate_source(NORB, NELEC, depth, seed)
    package, compiled_parameters, compiled_qubits = build_hugr(
        NORB, NELEC, depth=depth, seed=seed
    )

    alpha_pairs = [pair for pair in pairs if pair[0] < NORB]
    beta_pairs = [pair for pair in pairs if pair[0] >= NORB]
    cross_sector_pairs = [
        pair for pair in pairs if (pair[0] < NORB) != (pair[1] < NORB)
    ]
    max_forbidden_amplitude = validate_hop_decomposition()
    checks = {
        "hugr_compiled": type(package).__name__ == "Package",
        "n_qubits_is_56": n_qubits == compiled_qubits == NQUBITS,
        "hf_has_14_x_gates": source.count("    x(q") == sum(NELEC),
        "all_qubits_measured_once": source.count('    result("q') == NQUBITS,
        "parameter_count_matches": n_parameters == compiled_parameters == len(pairs),
        "alpha_beta_pair_counts_match": len(alpha_pairs) == len(beta_pairs),
        "no_cross_spin_hops": not cross_sector_pairs,
        "hop_preserves_particle_number": max_forbidden_amplitude < 1e-12,
    }
    return {
        "depth": depth,
        "seed": seed,
        "n_qubits": n_qubits,
        "n_parameters": n_parameters,
        "n_hops": len(pairs),
        "n_cx_prefusion": 4 * len(pairs),
        "max_forbidden_hop_amplitude": max_forbidden_amplitude,
        "checks": checks,
        "passed": all(checks.values()),
    }


def remote_validation(depth: int, seed: int, max_cost: float) -> dict[str, Any]:
    import qnexus as qnx

    package, _, n_qubits = build_hugr(NORB, NELEC, depth=depth, seed=seed)
    project = qnx.projects.get_or_create(name=PROJECT)
    reference = qnx.hugr.upload(
        hugr_package=package,
        name=f"n2-56q-brick-d{depth}-seed{seed}",
        project=project,
    )

    estimates = qnx.hugr.cost_confidence(
        programs=[reference, reference],
        n_shots=[1, 100],
        project=project,
    )
    cost_1, confidence_1 = estimates[0]
    cost_100, confidence_100 = estimates[1]
    marginal = (float(cost_100) - float(cost_1)) / 99.0
    overhead = float(cost_1) - marginal

    result = qnx.execute(
        programs=[reference],
        backend_config=qnx.QuantinuumConfig(device_name=DEVICE),
        n_shots=[1],
        n_qubits=[n_qubits],
        max_cost=[max_cost],
        project=project,
        name=f"n2-56q-brick-d{depth}-syntax-check",
    )
    return {
        "device": DEVICE,
        "syntax_check_passed": result is not None,
        "cost_1_shot_hqc": float(cost_1),
        "cost_100_shots_hqc": float(cost_100),
        "confidence_1_shot_pct": float(confidence_1),
        "confidence_100_shots_pct": float(confidence_100),
        "fixed_overhead_hqc": overhead,
        "marginal_hqc_per_shot": marginal,
        "shots_per_1000_hqc": (
            math.floor((1000.0 - overhead) / marginal) if marginal > 0 else None
        ),
        "shots_per_5000_hqc": (
            math.floor((5000.0 - overhead) / marginal) if marginal > 0 else None
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depths", type=parse_int_csv, default=[1, 2, 4])
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="compile HUGR and run invariants locally without Nexus uploads",
    )
    parser.add_argument(
        "--syntax-max-cost",
        type=float,
        default=10.0,
        help="hard guard for each free Helios-1SC syntax-check job",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.syntax_max_cost <= 5.0:
        raise SystemExit("--syntax-max-cost must be greater than Helios's 5 HQC minimum")

    report: dict[str, Any] = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "N2 CAS(14e,28o) Helios sampling-circuit preflight",
        "not_an_energy_calculation": True,
        "ansatz": "HF-seeded number-preserving random brick-wall Givens baseline",
        "scientific_status": (
            "Syntax/cost baseline only; parameters are not chemistry-optimised."
        ),
        "n_spatial_orbitals": NORB,
        "n_qubits": NQUBITS,
        "n_electrons": sum(NELEC),
        "n_alpha": NELEC[0],
        "n_beta": NELEC[1],
        "git": git_metadata(),
        "circuits": [],
    }

    failed = False
    for depth in args.depths:
        print(f"[local] depth={depth}: compiling 56-qubit Guppy/HUGR...", flush=True)
        local = local_validation(depth, args.seed)
        entry: dict[str, Any] = {"local": local}
        if not local["passed"]:
            failed = True
            print(f"[local] depth={depth}: FAILED {local['checks']}", flush=True)
        else:
            print(
                f"[local] depth={depth}: PASS, {local['n_hops']} hops, "
                f"{local['n_cx_prefusion']} pre-fusion CX",
                flush=True,
            )

        if not args.local_only and local["passed"]:
            print(f"[{DEVICE}] depth={depth}: uploading and syntax-checking...", flush=True)
            try:
                remote = remote_validation(depth, args.seed, args.syntax_max_cost)
                entry["remote"] = remote
                print(
                    f"[{DEVICE}] depth={depth}: PASS, marginal "
                    f"{remote['marginal_hqc_per_shot']:.3f} HQC/shot",
                    flush=True,
                )
            except Exception as exc:
                failed = True
                entry["remote"] = {
                    "device": DEVICE,
                    "syntax_check_passed": False,
                    "error": repr(exc),
                }
                print(f"[{DEVICE}] depth={depth}: FAILED: {exc!r}", flush=True)

        report["circuits"].append(entry)
        atomic_write_json(args.output, report)

    report["passed"] = not failed
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    atomic_write_json(args.output, report)
    print(f"Wrote {args.output.expanduser().resolve()}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
