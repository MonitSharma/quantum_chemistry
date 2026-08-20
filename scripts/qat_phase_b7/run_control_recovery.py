"""Run the frozen B6 recovery engine for one B7 control and enrich its result."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--control-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args, runner_args = parser.parse_known_args()
    if "--output" in runner_args or "--control-manifest" in runner_args:
        parser.error("wrapper owns --output and --control-manifest")
    manifest_path = args.control_manifest if args.control_manifest.is_absolute() else ROOT / args.control_manifest
    output = args.output if args.output.is_absolute() else ROOT / args.output
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest.get("control") or not manifest.get("source_proposal_hash"):
        parser.error("control manifest must contain control and source_proposal_hash")
    command = [sys.executable, str(ROOT / "scripts/qat_phase_b5/run_incremental_higher_rank_recovery.py"), *runner_args, "--output", str(output)]
    subprocess.run(command, cwd=ROOT, check=True)
    payload = json.loads(output.read_text(encoding="utf-8"))
    iteration_metrics = payload.get("iteration_metrics", [])
    determinant_manifest = ROOT / payload["determinant_manifest"]
    determinants = json.loads(determinant_manifest.read_text(encoding="utf-8"))["determinants"]
    from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
    from scripts.qat_phase_b5.run_higher_rank_recovery_screen import rank_summary

    dets = [Determinant(int(item["alpha"]), int(item["beta"])) for item in determinants]
    summary = rank_summary(dets, get_hf_determinant(15, 15))
    payload.update({
        "control": manifest["control"],
        "initial_anchor_hash": manifest.get("initial_anchor_hash"),
        "source_proposal_hash": manifest["source_proposal_hash"],
        "control_manifest": str(manifest_path.relative_to(ROOT)),
        "overlap_against_c0_g128": manifest.get("overlap_against_c0_g128"),
        "rank_counts": summary["rank_counts"],
        "rank_3_plus_count": summary["rank_3_plus_count"],
        "mixed_spin_count": summary["mixed_spin_count"],
        "candidate_generation_s": float(sum(item.get("candidate_generation_s", 0.0) for item in iteration_metrics)),
        "merge_s": float(sum(item.get("merge_s", 0.0) for item in iteration_metrics)),
        "scoring_s": float(sum(item.get("scoring_s", 0.0) for item in iteration_metrics)),
        "diagonalization_s": float(sum(item.get("diagonalization_s", 0.0) for item in iteration_metrics)),
        "peak_rss_bytes": max((int(item.get("peak_rss_bytes") or 0) for item in iteration_metrics), default=0),
        "proposal_evaluations": int(sum(item.get("coupling_evaluations", 0) for item in iteration_metrics)),
    })
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
