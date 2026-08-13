"""Run a zero-HQC structured Ext-SQD recovery screen from local samples.

The sampled determinant ordering is retained as the frozen quantum proposal.
Connected singles/doubles are generated only after that proposal is fixed and
are selected by the existing coefficient-dependent dynamic-SCI implementation.
This is a local recovery diagnostic; it does not submit or cost a circuit.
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

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import records_to_dict, run_dynamic_sci
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_1k.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_quantum_ordering(path: Path, candidate: str | None) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive.files)
        if not names:
            raise ValueError("sample archive has no arrays")
        if candidate is None:
            if len(names) != 1:
                raise ValueError(f"candidate is required for multi-candidate archive: {names}")
            candidate = names[0]
        if candidate not in archive:
            raise KeyError(f"candidate {candidate!r} not in archive {names}")
        samples = np.asarray(archive[candidate], dtype=bool)
    # The correlated sampler archives the SQD convention
    # [beta_(n-1)..beta_0 | alpha_(n-1)..alpha_0]. Convert each row to the
    # canonical [alpha_0..alpha_(n-1) | beta_0..beta_(n-1)] representation
    # before applying the shared frozen ranking helper.
    canonical_rows = sqd_samples_to_canonical(samples)
    ordering, metadata = rank_quantum_samples(canonical_rows, nelec=NELEC)
    # The HF determinant is permitted only as an explicit part of the sampled
    # proposal; adding it here would hide a support defect. The focused sample
    # already contains it, and this check makes that invariant visible.
    hf = get_hf_determinant(*NELEC)
    return ordering, {
        "candidate": candidate,
        "shots": int(len(samples)),
        "sample_shape": list(samples.shape),
        "decoder": "SQD beta-MSB/alpha-MSB to canonical alpha-low-bit/beta-low-bit before ranking",
        "sample_sha256": sha256(path),
        "rank_metadata": metadata,
        "hf_present_in_quantum_ordering": bool(hf in ordering),
    }


def sqd_samples_to_canonical(samples: np.ndarray) -> np.ndarray:
    """Convert SQD beta-MSB/alpha-MSB rows to canonical alpha/beta rows."""
    samples = np.asarray(samples, dtype=bool)
    if samples.ndim != 2 or samples.shape[1] == 0 or samples.shape[1] % 2:
        raise ValueError("SQD samples must be a non-empty 2D array with an even bit count")
    norb = samples.shape[1] // 2
    return np.asarray(
        [Determinant.from_sqd_convention(row).to_bool_array(norb) for row in samples],
        dtype=bool,
    )


def run_one(initial: list[Determinant], h1e, eri, ecore, *, method: str, target_size: int, batch_size: int, coefficient_core: int | None, max_iterations: int) -> dict:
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
    return {
        "method": method,
        "target_size": target_size,
        "batch_size": batch_size,
        "coefficient_core": coefficient_core,
        "max_iterations": max_iterations,
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "returned_basis_size": len(basis),
        "terminal_energy_Eh": None if terminal is None else float(terminal.energy_Eh),
        "terminal_residual_norm": None if terminal is None else float(terminal.residual_norm),
        "records": records_to_dict(records),
        "coefficient_count": len(coefficients),
        "basis_hash_ordered": ordered_determinant_hash(basis),
        "basis_manifest": [{"alpha": int(det.alpha), "beta": int(det.beta)} for det in basis],
        "trace_selected_count": sum(1 for row in trace.values() if row.get("selected_iteration") not in (-1, None)),
        "wall_time_s": time.perf_counter() - started,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run structured local recovery from a frozen sample archive")
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--methods", nargs="+", choices=("HCI_TOP_B", "EN_TOP_B", "ASCI_STYLE_TOP_B"), default=["HCI_TOP_B", "ASCI_STYLE_TOP_B"])
    parser.add_argument("--targets", nargs="+", type=int, default=[100, 500])
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--coefficient-core", type=int, default=50)
    parser.add_argument("--max-iterations", type=int, default=9)
    args = parser.parse_args()
    if any(value <= 0 for value in args.targets) or args.batch_size <= 0 or args.max_iterations <= 0:
        parser.error("targets, batch-size, and max-iterations must be positive")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, metadata = load_quantum_ordering(samples, args.candidate)
    h1e, eri, ecore = load_integrals()
    runs = []
    for method in args.methods:
        for target_size in args.targets:
            if len(ordering) > target_size:
                # A larger proposal is not truncated: the structured recovery
                # starts from all frozen quantum support and must report that
                # it cannot fit if the requested budget is smaller.
                continue
            runs.append(run_one(ordering, h1e, eri, ecore, method=method, target_size=target_size, batch_size=args.batch_size, coefficient_core=args.coefficient_core, max_iterations=args.max_iterations))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_SCREEN",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_metadata": metadata,
        "proposal_policy": "quantum frequency/first-seen ordering frozen before connected singles/doubles expansion",
        "expansion_policy": "existing dynamic_sci coefficient-dependent HCI/EN/ASCI-style external selection",
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "runs": runs,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    # A file cannot contain a hash of its own final bytes.  The recorded hash
    # therefore covers the canonical JSON payload with this field set to null;
    # the scope is explicit so validators and readers do not mistake it for a
    # self-referential file digest.
    payload["output_hash_scope"] = "canonical JSON payload with output_sha256=null"
    payload["output_sha256"] = None
    hash_input = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    payload["output_sha256"] = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "initial_support": len(ordering), "runs": len(runs), "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
