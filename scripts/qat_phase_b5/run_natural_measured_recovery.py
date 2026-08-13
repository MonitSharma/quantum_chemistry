"""Run measured-only Ext-SQD recovery in the public natural-orbital basis.

The sample archive is the sole proposal source.  The public natural support is
used only as a separate reference elsewhere in B5 and is never appended to
the recovery basis.  This runner exists because the earlier recovery screen
was hard-wired to the canonical FCIDUMP while the natural target-graph samples
use a unitarily related Hamiltonian.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, records_to_dict, run_dynamic_sci
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from scripts.qat_phase_b5.run_large_support_recovery_screen import load_ordering
from scripts.qat_phase_b5.run_natural_target_graph_screen import load_fcidump

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_angle_sweep.npz"
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/natural_measured_recovery.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_one(anchor, h1e, eri, ecore, *, method: str, target_size: int, batch_size: int, coefficient_core: int | None, max_iterations: int) -> dict:
    started = time.perf_counter()
    initial = anchor
    trace = {}
    basis, records, coefficients = run_dynamic_sci(
        initial,
        h1e,
        eri,
        ecore,
        NELEC,
        method=method,
        max_determinants=target_size,
        batch_size=batch_size,
        coefficient_core=coefficient_core,
        max_iterations=max_iterations,
        trace=trace,
    )
    terminal = records[-1] if records else None
    matrix, sparse_stats = build_sparse_hamiltonian(basis, len(h1e), h1e, eri, ecore, NELEC)
    vector = np.asarray([coefficients[det] for det in basis], dtype=float)
    norm = float(np.linalg.norm(vector))
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("dynamic-SCI coefficient vector is invalid")
    vector /= norm
    hvector = matrix @ vector
    energy = float(np.dot(vector, hvector))
    residual = float(np.linalg.norm(hvector - energy * vector))
    return {
        "method": method,
        "anchor_size": len(initial),
        "target_size": target_size,
        "batch_size": batch_size,
        "coefficient_core": coefficient_core,
        "max_iterations": max_iterations,
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "returned_basis_size": len(basis),
        "terminal_energy_Eh": None if terminal is None else float(terminal.energy_Eh),
        "terminal_residual_norm": None if terminal is None else float(terminal.residual_norm),
        "final_energy_Eh": energy,
        "final_residual_norm": residual,
        "final_converged": bool(np.isfinite(energy) and np.isfinite(residual)),
        "final_sparse_build_s": float(sparse_stats.wall_time_s),
        "records": records_to_dict(records),
        "basis_hash_ordered": ordered_determinant_hash(basis),
        "anchor_hash_ordered": ordered_determinant_hash(initial),
        "trace_selected_count": sum(1 for row in trace.values() if row.get("selected_iteration") not in (-1, None)),
        "wall_time_s": time.perf_counter() - started,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--anchor-sizes", nargs="+", type=int, default=[99])
    parser.add_argument("--methods", nargs="+", choices=("HCI_TOP_B", "EN_TOP_B"), default=["EN_TOP_B"])
    parser.add_argument("--target-size", type=int, default=2500)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--coefficient-core", type=int, default=99)
    parser.add_argument("--max-iterations", type=int, default=4)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.target_size <= 0 or args.batch_size <= 0 or args.coefficient_core <= 0 or args.max_iterations <= 0:
        parser.error("target-size, batch-size, coefficient-core, and max-iterations must be positive")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, sample_metadata = load_ordering(samples, args.candidate)
    if any(size <= 0 or size > len(ordering) for size in args.anchor_sizes):
        parser.error(f"anchor sizes must be in [1, {len(ordering)}]")
    h1e, eri, ecore = load_fcidump(fcidump)
    runs = []
    for anchor_size in args.anchor_sizes:
        anchor = ordering[:anchor_size]
        for method in args.methods:
            runs.append(run_one(anchor, h1e, eri, ecore, method=method, target_size=args.target_size, batch_size=args.batch_size, coefficient_core=args.coefficient_core, max_iterations=args.max_iterations))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_NATURAL_MEASURED_EXT_SQD_RECOVERY",
        "system": "2fe_2s_30e_20o",
        "basis": "public natural-orbital FCIDUMP; measured samples are decoded in the same basis",
        "hamiltonian_source": str(fcidump.relative_to(ROOT)),
        "hamiltonian_sha256": sha256(fcidump),
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_metadata": sample_metadata,
        "candidate": args.candidate,
        "proposal_policy": "frequency/first-seen ordering from one frozen measured archive; no public support injection",
        "recovery_policy": "dynamic SCI connected singles/doubles selected by measured-anchor coefficients; no Hamiltonian-ranked padding",
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "runs": runs,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = min(runs, key=lambda row: row["final_energy_Eh"])
    print(json.dumps({"status": payload["status"], "candidate": args.candidate, "measured_ordering": len(ordering), "best": {key: best[key] for key in ("method", "anchor_size", "final_energy_Eh", "final_residual_norm", "returned_basis_size")}, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
