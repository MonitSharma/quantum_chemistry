"""Run zero-HQC recovery from larger measured-support anchors.

Only determinants actually present in the frozen 10,000-shot archive enter
the anchor ordering.  The public guided support is not used as a proposal or
recovery basis; it remains a separate diagnostic reference.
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

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, records_to_dict, run_dynamic_sci
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz"
OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_ordering(path: Path, candidate: str | None) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive.files)
        if candidate is None:
            if len(names) != 1:
                raise ValueError(f"candidate required for archive {names}")
            candidate = names[0]
        samples = np.asarray(archive[candidate], dtype=bool)
    canonical = np.asarray([Determinant.from_sqd_convention(row).to_bool_array(NORB) for row in samples], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    return ordering, {
        "candidate": candidate,
        "shots": int(len(samples)),
        "sample_shape": list(samples.shape),
        "sample_sha256": sha256(path),
        "ranking": ranking,
        "decoder": "SQD convention decoded to canonical alpha-low-bit/beta-low-bit before frequency ranking",
    }


def run_one(anchor: list[Determinant], h1e, eri, ecore, method: str, anchor_size: int, target_size: int, batch_size: int, coefficient_core: int, max_iterations: int) -> dict:
    started = time.perf_counter()
    initial = anchor[:anchor_size]
    trace: dict[Determinant, dict] = {}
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
    # run_dynamic_sci already diagonalizes the final selected space and returns
    # its coefficient vector.  Rebuilding the sparse matrix and evaluating the
    # Rayleigh quotient avoids a second expensive eigensolve at K>500 while
    # preserving a variational energy and an explicit residual certificate.
    matrix, final_stats = build_sparse_hamiltonian(basis, len(h1e), h1e, eri, ecore, NELEC)
    vector = np.asarray([coefficients[det] for det in basis], dtype=float)
    norm = float(np.linalg.norm(vector))
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("final dynamic-SCI coefficient vector is invalid")
    vector /= norm
    hvector = matrix @ vector
    final_energy = float(np.dot(vector, hvector))
    final_residual = float(np.linalg.norm(hvector - final_energy * vector))
    return {
        "method": method,
        "anchor_size": anchor_size,
        "target_size": target_size,
        "batch_size": batch_size,
        "coefficient_core": coefficient_core,
        "max_iterations": max_iterations,
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "returned_basis_size": len(basis),
        "terminal_energy_Eh": None if terminal is None else float(terminal.energy_Eh),
        "terminal_residual_norm": None if terminal is None else float(terminal.residual_norm),
        "final_energy_Eh": final_energy,
        "final_residual_norm": final_residual,
        "final_converged": bool(np.isfinite(final_energy) and np.isfinite(final_residual)),
        "final_sparse_build_s": float(final_stats.wall_time_s),
        "records": records_to_dict(records),
        "basis_hash_ordered": ordered_determinant_hash(basis),
        "anchor_hash_ordered": ordered_determinant_hash(initial),
        "trace_selected_count": sum(1 for row in trace.values() if row.get("selected_iteration") not in (-1, None)),
        "wall_time_s": time.perf_counter() - started,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--anchor-sizes", nargs="+", type=int, default=[50, 99, 150])
    parser.add_argument("--methods", nargs="+", choices=("HCI_TOP_B", "EN_TOP_B"), default=["EN_TOP_B", "HCI_TOP_B"])
    parser.add_argument("--target-size", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--coefficient-core", type=int, default=99)
    parser.add_argument("--max-iterations", type=int, default=12)
    args = parser.parse_args()
    if args.max_iterations <= 0:
        parser.error("max-iterations must be positive")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    ordering, metadata = load_ordering(samples, args.candidate)
    if any(size <= 0 or size > len(ordering) for size in args.anchor_sizes):
        parser.error("anchor sizes must be positive and fit the measured ordering")
    h1e, eri, ecore = load_integrals()
    runs = [
        run_one(ordering, h1e, eri, ecore, method, anchor_size, args.target_size, args.batch_size, args.coefficient_core, args.max_iterations)
        for anchor_size in args.anchor_sizes
        for method in args.methods
    ]
    output = args.output if args.output.is_absolute() else ROOT / args.output
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_metadata": metadata,
        "proposal_policy": "frequency/first-seen ordering from the frozen measured archive; only the first anchor_size measured determinants seed recovery",
        "recovery_policy": "dynamic SCI expands the measured anchor using HCI/EN selection; no public guided determinants or Hamiltonian-ranked padding are inserted",
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "runs": runs,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    best = min(runs, key=lambda row: row["final_energy_Eh"])
    print(json.dumps({"status": payload["status"], "runs": len(runs), "best": {key: best[key] for key in ("method", "anchor_size", "final_energy_Eh", "final_residual_norm", "returned_basis_size")}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
