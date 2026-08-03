"""Run and record the canonical CCSD proposal-generator diagnostic in WSL."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.matched_proposal_baselines import generate_ccsd_amplitude_proposals
from chemistry.budget_sqd.system import CanonicalSystem


def main() -> None:
    system = CanonicalSystem.load(ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    proposal = generate_ccsd_amplitude_proposals(
        system.norb, system.nelec, system.h1e, system.eri, system.ecore, 2000
    )
    payload = {
        "schema_version": 1,
        "system": "2fe_2s_30e_20o",
        "requested_K": 2000,
        "returned_K": proposal.returned_k,
        "converged": proposal.converged,
        "reference_included": proposal.reference_included,
        "determinant_hash": proposal.determinant_hash,
        "software_versions": proposal.software_versions,
        "parameters": proposal.parameters,
        "warnings": proposal.warnings,
        "wall_time_seconds": proposal.wall_time_seconds,
        "cpu_time_seconds": proposal.cpu_time_seconds,
        "peak_memory_bytes": proposal.peak_memory_bytes,
    }
    output = ROOT / "results/budget_sqd_2fe2s/ccsd_diagnostic.json"
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
