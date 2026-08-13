"""Evaluate a fixed two-stratum local sampler ensemble with frozen recovery.

The two input archives are immutable local outputs from prospective sampler
circuits.  This script only concatenates their measured rows, ranks the union
by the shared frequency/first-seen rule, and runs the existing variational
dynamic-SCI recovery.  It does not add HF, public Davidson determinants, or
any other classical support to the proposal set.

This is a zero-HQC diagnostic.  A positive result would still require a
prospectively frozen shot allocation and separate hardware costing before any
provider call.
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
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery.json"
DEFAULT_SOURCES = (
    ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz",
    ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.npz",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_rows(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=bool)
    if samples.ndim != 2 or samples.shape[1] != 40:
        raise ValueError(f"expected a (shots, 40) SQD array, got {samples.shape}")
    return np.asarray(
        [Determinant.from_sqd_convention(row).to_bool_array(20) for row in samples],
        dtype=bool,
    )


def load_source(path: Path, candidate: str | None) -> tuple[np.ndarray, dict]:
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive.files)
        if not names:
            raise ValueError(f"empty sample archive: {path}")
        selected = candidate
        if selected is None:
            if len(names) != 1:
                raise ValueError(f"candidate is required for multi-array archive: {names}")
            selected = names[0]
        if selected not in archive:
            raise KeyError(f"candidate {selected!r} not in {names}")
        samples = np.asarray(archive[selected], dtype=bool)
    return canonical_rows(samples), {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256(path),
        "candidate": selected,
        "shots": int(samples.shape[0]),
        "shape": list(samples.shape),
        "bit_convention": "SQD beta-MSB/alpha-MSB decoded to canonical alpha-low-bit/beta-low-bit",
    }


def recover(initial: list[Determinant], h1e, eri, ecore, target_size: int, *, method: str, batch_size: int, coefficient_core: int, max_iterations: int) -> dict:
    started = time.perf_counter()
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
    # Recompute the final Rayleigh quotient from the returned coefficient
    # dictionary.  The dynamic-SCI terminal eigensolver record can precede the
    # final coefficient update by one iteration; the replay is the certified
    # Tracker-facing value.
    matrix, sparse_stats = build_sparse_hamiltonian(basis, len(h1e), h1e, eri, ecore, NELEC)
    vector = np.asarray([coefficients[det] for det in basis], dtype=float)
    norm = float(np.linalg.norm(vector))
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("final dynamic-SCI coefficient vector is invalid")
    vector /= norm
    hvector = matrix @ vector
    final_energy = float(np.dot(vector, hvector))
    final_residual = float(np.linalg.norm(hvector - final_energy * vector))
    return {
        "target_size": int(target_size),
        "method": method,
        "batch_size": int(batch_size),
        "coefficient_core": int(coefficient_core),
        "max_iterations": int(max_iterations),
        "initial_support_size": int(len(initial)),
        "returned_basis_size": int(len(basis)),
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "terminal_energy_Eh": None if terminal is None else float(terminal.energy_Eh),
        "terminal_residual_norm": None if terminal is None else float(terminal.residual_norm),
        "final_energy_Eh": final_energy,
        "final_residual_norm": final_residual,
        "final_converged": bool(np.isfinite(final_energy) and np.isfinite(final_residual)),
        "final_sparse_build_s": float(sparse_stats.wall_time_s),
        "records": records_to_dict(records),
        "basis_hash_ordered": ordered_determinant_hash(basis),
        "trace_selected_count": int(sum(1 for row in trace.values() if row.get("selected_iteration") not in (-1, None))),
        "wall_time_s": float(time.perf_counter() - started),
        "coefficient_count": int(len(coefficients)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a zero-HQC union-of-samplers recovery screen")
    parser.add_argument("--source", action="append", type=Path, help="NPZ archive; repeat for each ensemble stratum")
    parser.add_argument("--candidate", action="append", help="candidate array name matching each --source")
    parser.add_argument("--targets", nargs="+", type=int, default=[500, 2500])
    parser.add_argument("--anchor-size", type=int, default=None, help="fixed measured-support anchor size used for every recovery budget")
    parser.add_argument("--method", choices=("HCI_TOP_B", "EN_TOP_B", "ASCI_STYLE_TOP_B"), default="EN_TOP_B")
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--coefficient-core", type=int, default=99)
    parser.add_argument("--max-iterations", type=int, default=6)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    sources = args.source or list(DEFAULT_SOURCES)
    candidates = args.candidate or [None] * len(sources)
    if len(candidates) != len(sources):
        parser.error("--candidate must be supplied once per --source when used")
    if any(target <= 0 for target in args.targets) or args.batch_size <= 0 or args.coefficient_core <= 0 or args.max_iterations <= 0 or (args.anchor_size is not None and args.anchor_size <= 0):
        parser.error("targets, batch-size, coefficient-core, and max-iterations must be positive")

    started = time.perf_counter()
    rows_by_source = []
    source_records = []
    for raw_path, candidate in zip(sources, candidates):
        path = raw_path if raw_path.is_absolute() else ROOT / raw_path
        rows, record = load_source(path, candidate)
        rows_by_source.append(rows)
        source_records.append(record)
    rows = np.concatenate(rows_by_source, axis=0)
    ordering, ranking = rank_quantum_samples(rows, nelec=NELEC)
    h1e, eri, ecore = load_integrals()
    results = []
    anchor_size = args.anchor_size
    if anchor_size is not None and any(anchor_size > target for target in args.targets):
        parser.error("anchor-size cannot exceed any requested target")
    # By default a fixed-K comparison uses the top-K measured proposal
    # support.  An explicit anchor reproduces the earlier 99-determinant
    # measured-support protocol and lets us compare ensembles at the same
    # downstream expansion budget.
    for target in args.targets:
        initial_size = anchor_size if anchor_size is not None else target
        initial = ordering[:initial_size] if len(ordering) > initial_size else ordering
        results.append(recover(initial, h1e, eri, ecore, target, method=args.method, batch_size=args.batch_size, coefficient_core=args.coefficient_core, max_iterations=args.max_iterations))

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_SAMPLER_ENSEMBLE_RECOVERY",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": "results/qat_phase_b5_2fe2s/reference/tracker_2fe_2s_30e_20o_canonical.fcidump",
        "proposal_policy": "union of frozen measured rows from two prospective sampler strata; frequency/first-seen ranking before recovery",
        "no_classical_support_injection": True,
        "source_archives": source_records,
        "combined_shots": int(len(rows)),
        "combined_unique_valid_determinants": int(len(ordering)),
        "combined_ranking": ranking,
        "recovery_policy": "shared dynamic-SCI EN_TOP_B recovery; explicit measured anchor when supplied, otherwise top-K measured support",
        "anchor_size": None if anchor_size is None else int(anchor_size),
        "results": results,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started),
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "combined_unique": len(ordering), "results": [{"target": r["target_size"], "energy_Eh": r["final_energy_Eh"], "returned": r["returned_basis_size"]} for r in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
