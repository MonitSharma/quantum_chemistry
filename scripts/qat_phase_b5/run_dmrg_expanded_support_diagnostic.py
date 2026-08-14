"""Check the orbital-order mapping of the partial SU(2)-to-Sz DMRG export.

The source MPS is partial/non-converged, so this is a reference diagnostic
only.  It compares the supplied sampled spin strings in their internal site
ordering with the same strings explicitly permuted into canonical FCIDUMP
ordering.  Neither representation is inserted into a quantum proposal or a
production recovery basis.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NELEC = (15, 15)
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/dmrg/su2_sz_determinant_expansion_partial.npz"
DEFAULT_EXTRACTION = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_expanded_support_mapping_diagnostic.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def masks_to_rows(alpha: np.ndarray, beta: np.ndarray, ordering: np.ndarray | None) -> np.ndarray:
    rows = np.zeros((len(alpha), 2 * NORB), dtype=bool)
    for index, (alpha_mask, beta_mask) in enumerate(zip(alpha, beta)):
        a = int(alpha_mask)
        b = int(beta_mask)
        for source_site in range(NORB):
            target_orbital = source_site if ordering is None else int(ordering[source_site])
            rows[index, target_orbital] = bool((a >> source_site) & 1)
            rows[index, NORB + target_orbital] = bool((b >> source_site) & 1)
    return rows


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    ordering, metadata = rank_quantum_samples(rows, nelec=NELEC)
    result = {
        "shots": int(len(rows)),
        "valid_shots": int(metadata["valid_shots"]),
        "invalid_shots": int(metadata["invalid_shots"]),
        "unique_valid_determinants": int(len(ordering)),
        "fixed_budget_variational": {},
    }
    for k in (100, 500):
        if len(ordering) < k:
            result["fixed_budget_variational"][str(k)] = {"status": "support_shortfall"}
        else:
            projection = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            result["fixed_budget_variational"][str(k)] = {
                "energy_Eh": float(projection.variational_energy),
                "residual_norm": float(projection.residual_norm),
                "converged": bool(projection.converged),
            }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--extraction", type=Path, default=DEFAULT_EXTRACTION)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    extraction = args.extraction if args.extraction.is_absolute() else ROOT / args.extraction
    output = args.output if args.output.is_absolute() else ROOT / args.output
    with np.load(samples, allow_pickle=False) as archive:
        alpha = np.asarray(archive["sampled_alpha_strings"], dtype=np.uint64)
        beta = np.asarray(archive["sampled_beta_strings"], dtype=np.uint64)
    metadata = json.loads(extraction.read_text(encoding="utf-8"))
    ordering = np.asarray(metadata["ordering_indices"], dtype=int)
    if alpha.shape != beta.shape or alpha.ndim != 1 or ordering.shape != (NORB,):
        raise ValueError("inconsistent DMRG export shapes")
    if sorted(ordering.tolist()) != list(range(NORB)):
        raise ValueError("DMRG ordering is not a permutation")
    h1e, eri, ecore = load_integrals()
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DMRG_EXPANDED_SUPPORT_MAPPING_DIAGNOSTIC",
        "system": "2fe_2s_30e_20o",
        "source_samples": str(samples.relative_to(ROOT)),
        "source_samples_sha256": sha256(samples),
        "source_extraction": str(extraction.relative_to(ROOT)),
        "source_extraction_sha256": sha256(extraction),
        "ordering_indices_site_to_canonical": ordering.tolist(),
        "sample_count": int(len(alpha)),
        "interpretation": "partial/non-converged DMRG reference diagnostic; no DMRG determinant is inserted into quantum proposals or production recovery",
        "hamiltonian_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "raw_internal_site_order": analyze(masks_to_rows(alpha, beta, None), h1e, eri, ecore),
        "mapped_canonical_fcidump_order": analyze(masks_to_rows(alpha, beta, ordering), h1e, eri, ecore),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "raw": payload["raw_internal_site_order"],
        "mapped": payload["mapped_canonical_fcidump_order"],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
