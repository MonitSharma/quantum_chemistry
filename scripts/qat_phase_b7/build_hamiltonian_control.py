"""Build the C3 Hamiltonian-only perturbative anchor control."""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b7.b7_common import ANCHOR_SIZE, BATCH_SIZE, COEFFICIENT_CORE, EXPECTED_FCIDUMP_SHA256, FCIDUMP, METHOD, NELEC, NORB, canonical_sha256, determinant_dict, determinants_from_manifest, excitation_key, overlap_metrics, rank_summary, sha256_path


def build_control() -> tuple[list[Determinant], list[dict]]:
    h1e, eri, ecore = load_integrals()
    hf = get_hf_determinant(*NELEC)
    energy = _diagonal(hf, NORB, h1e, eri, ecore)
    scored = []
    for candidate in connected_determinants(hf, NORB):
        diagonal = _diagonal(candidate, NORB, h1e, eri, ecore)
        coupling = joint_matrix_element(hf, candidate, NORB, h1e, eri, ecore)
        score = abs(coupling) / max(abs(energy - diagonal), 1e-12)
        scored.append({"determinant": candidate, "score": float(score), "coupling": float(coupling), "diagonal": float(diagonal)})
    scored.sort(key=lambda item: (-item["score"], item["determinant"].alpha, item["determinant"].beta))
    anchors = [hf] + [item["determinant"] for item in scored[: ANCHOR_SIZE - 1]]
    if len(anchors) != ANCHOR_SIZE or len(set(anchors)) != ANCHOR_SIZE:
        raise RuntimeError("Hamiltonian control failed anchor count or uniqueness invariant")
    return anchors, [{"determinant": determinant_dict(item["determinant"]), "score": item["score"], "coupling": item["coupling"], "diagonal": item["diagonal"]} for item in scored]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive-output", type=Path, required=True)
    args = parser.parse_args()
    output_path = (args.output if args.output.is_absolute() else ROOT / args.output).resolve()
    archive_output = (args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output).resolve()
    if sha256_path(FCIDUMP) != EXPECTED_FCIDUMP_SHA256:
        parser.error("canonical FCIDUMP hash mismatch")
    anchors, proposals = build_control()
    hf = get_hf_determinant(*NELEC)
    proposal_records = proposals
    archive_name = "C3_HAMILTONIAN_PERTURBATIVE"
    archive_output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(archive_output, **{archive_name: np.asarray([det.to_sqd_convention(NORB) for det in anchors], dtype=np.uint8)})
    payload = {
        "schema_version": 1, "status": "B7_C3_HAMILTONIAN_CONTROL_READY", "control": "C3_HAMILTONIAN_PERTURBATIVE", "system": "2fe_2s_30e_20o",
        "canonical_fcidump_sha256": EXPECTED_FCIDUMP_SHA256, "anchor_size": ANCHOR_SIZE, "target_size": 10000, "batch_size": BATCH_SIZE, "coefficient_core": COEFFICIENT_CORE, "method": METHOD,
        "initial_anchor_hash": ordered_determinant_hash(anchors), "determinants": [determinant_dict(det) for det in anchors], "rank_summary": rank_summary(anchors, hf),
        "proposal_score": "abs(H_ai * c_i) / max(abs(E - H_aa), 1e-12), with i=HF, c_i=1; deterministic score desc then alpha/beta",
        "initial_proposal_cost": {"candidate_count": len(proposals), "coupling_evaluations": len(proposals), "diagonal_evaluations": len(proposals), "source": "exact canonical Hamiltonian only"},
        "source_proposal_hash": canonical_sha256([determinant_dict(det) for det in anchors]), "proposal_list_sha256": canonical_sha256(proposal_records), "proposal_candidates": proposal_records, "overlap_against_c0_g128": overlap_metrics(anchors, determinants_from_manifest()[:ANCHOR_SIZE], hf),
        "archive": archive_output.relative_to(ROOT).as_posix(), "archive_candidate": archive_name, "archive_sha256": sha256_path(archive_output), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": platform.python_version()},
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
