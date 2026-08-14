"""Run a zero-HQC higher-rank selected-recovery screen.

The frozen measured support is the only proposal source.  This screen changes
the recovery policy, not the scientific sample: it allows the dynamic SCI
loop to expand from a larger coefficient core (or from the full current
selected space) over multiple connected singles/doubles iterations.  Those
successive Hamiltonian shells are the controlled higher-rank descendant
mechanism requested by the B5 protocol.  No public Davidson, DMRG, HF, or
Hamiltonian-ranked determinant is injected into the proposal set.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, records_to_dict, run_dynamic_sci
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/higher_rank_recovery_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_ordering(path: Path, candidate: str | None) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive.files)
        if not names:
            raise ValueError(f"sample archive has no arrays: {path}")
        if candidate is None:
            if len(names) != 1:
                raise ValueError(f"candidate is required for archive {names}")
            candidate = names[0]
        if candidate not in archive:
            raise KeyError(f"candidate {candidate!r} not in archive {names}")
        samples = np.asarray(archive[candidate], dtype=bool)
    if samples.ndim != 2 or samples.shape[1] != 2 * NORB:
        raise ValueError(f"expected SQD rows with {2 * NORB} bits, got {samples.shape}")
    canonical = np.asarray(
        [Determinant.from_sqd_convention(row).to_bool_array(NORB) for row in samples],
        dtype=bool,
    )
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC)
    return ordering, {
        "candidate": candidate,
        "shots": int(len(samples)),
        "sample_shape": list(samples.shape),
        "sample_sha256": sha256(path),
        "ranking": ranking,
        "decoder": "SQD beta-MSB/alpha-MSB decoded to canonical alpha-low-bit/beta-low-bit before frequency ranking",
    }


def rank_key(det: Determinant, hf: Determinant) -> str:
    return str(min(det.excitation_rank(hf), 4))


def rank_summary(determinants: list[Determinant], hf: Determinant) -> dict:
    counts = Counter(rank_key(det, hf) for det in determinants)
    mixed = sum(1 for det in determinants if det.alpha != hf.alpha and det.beta != hf.beta)
    return {
        "rank_counts": {str(rank): int(counts.get(str(rank), 0)) for rank in range(5)},
        "rank_3_plus_count": int(sum(counts.get(str(rank), 0) for rank in (3, 4))),
        "mixed_spin_count": int(mixed),
        "determinant_count": int(len(determinants)),
    }


def run_one(
    anchor: list[Determinant],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    hf: Determinant,
    *,
    method: str,
    target_size: int,
    batch_size: int,
    coefficient_core: int | None,
    max_iterations: int,
    collect_trace: bool,
) -> dict:
    started = time.perf_counter()
    trace: dict[Determinant, dict] | None = {} if collect_trace else None
    basis, records, coefficients = run_dynamic_sci(
        anchor,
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
    matrix, sparse_stats = build_sparse_hamiltonian(basis, NORB, h1e, eri, ecore, NELEC)
    vector = np.asarray([coefficients[det] for det in basis], dtype=float)
    norm = float(np.linalg.norm(vector))
    if norm <= 0.0 or not np.isfinite(norm):
        raise RuntimeError("final selected-CI coefficient vector is invalid")
    vector /= norm
    hvector = matrix @ vector
    energy = float(np.dot(vector, hvector))
    residual = float(np.linalg.norm(hvector - energy * vector))
    terminal = records[-1] if records else None
    return {
        "method": method,
        "target_size": int(target_size),
        "batch_size": int(batch_size),
        "coefficient_core": None if coefficient_core is None else int(coefficient_core),
        "max_iterations": int(max_iterations),
        "initial_anchor_size": int(len(anchor)),
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "returned_basis_size": int(len(basis)),
        "terminal_energy_Eh": None if terminal is None else float(terminal.energy_Eh),
        "terminal_residual_norm": None if terminal is None else float(terminal.residual_norm),
        "final_energy_Eh": energy,
        "final_residual_norm": residual,
        "final_rayleigh_replay": True,
        "rank_summary": rank_summary(basis, hf),
        "anchor_rank_summary": rank_summary(anchor, hf),
        "basis_hash_ordered": ordered_determinant_hash(basis),
        "anchor_hash_ordered": ordered_determinant_hash(anchor),
        "trace_selected_count": None if trace is None else int(sum(1 for row in trace.values() if row.get("selected_iteration") not in (-1, None))),
        "records": records_to_dict(records),
        "stored_space_edges": int(sparse_stats.stored_off_diagonal_elements),
        "wall_time_s": float(time.perf_counter() - started),
        "_basis": basis,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Screen higher-rank descendants from frozen measured support")
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--anchor-size", type=int, default=99)
    parser.add_argument("--target-size", type=int, default=2500)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--coefficient-core", type=int, default=None, help="use all current coefficients when omitted")
    parser.add_argument("--max-iterations", type=int, default=8)
    parser.add_argument("--method", choices=("EN_TOP_B", "ASCI_STYLE_TOP_B", "HCI_TOP_B"), default="EN_TOP_B")
    parser.add_argument("--trace", action="store_true", help="retain per-determinant selection trace; slower for large pools")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.anchor_size <= 0 or args.target_size <= 0 or args.batch_size <= 0 or args.max_iterations <= 0:
        parser.error("anchor-size, target-size, batch-size, and max-iterations must be positive")
    if args.anchor_size > args.target_size:
        parser.error("anchor-size cannot exceed target-size")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, sample_metadata = load_ordering(samples, args.candidate)
    if args.anchor_size > len(ordering):
        parser.error(f"anchor-size {args.anchor_size} exceeds measured support {len(ordering)}")
    anchor = ordering[: args.anchor_size]
    h1e, eri, ecore = load_integrals()
    hf = get_hf_determinant(*NELEC)
    result = run_one(
        anchor,
        h1e,
        eri,
        ecore,
        hf,
        method=args.method,
        target_size=args.target_size,
        batch_size=args.batch_size,
        coefficient_core=args.coefficient_core,
        max_iterations=args.max_iterations,
        collect_trace=args.trace,
    )
    basis = result.pop("_basis")
    manifest_path = output.with_name(output.stem + "_determinants.json")
    manifest = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_RECOVERY_DETERMINANT_MANIFEST",
        "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "ordering": "final selected-CI basis order returned by run_dynamic_sci",
        "determinant_count": len(basis),
        "determinants": [{"alpha": int(det.alpha), "beta": int(det.beta)} for det in basis],
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "command": " ".join(sys.argv),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result["determinant_manifest"] = str(manifest_path.relative_to(ROOT))
    result["determinant_manifest_sha256"] = sha256(manifest_path)
    result["determinant_manifest_count"] = len(basis)
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_HIGHER_RANK_RECOVERY_SCREEN",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_metadata": sample_metadata,
        "proposal_policy": "first 99 determinants from frozen measured frequency/first-seen ordering; no classical support injection",
        "recovery_policy": "multi-iteration connected singles/doubles selected by coefficient-dependent EN/HCI/ASCI scoring; higher-rank descendants arise only through successive Hamiltonian shells",
        "higher_rank_definition": "final determinants with excitation rank >=3 relative to RHF; rank-4 values are capped as 4_plus",
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "result": result,
        "output_hash_scope": "canonical JSON payload with output_sha256=null",
        "output_sha256": None,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    digest_input = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    payload["output_sha256"] = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "energy_Eh": result["final_energy_Eh"], "returned_basis": result["returned_basis_size"], "rank_summary": result["rank_summary"], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
