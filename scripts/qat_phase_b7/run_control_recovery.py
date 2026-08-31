"""Run the frozen B6 recovery engine for one B7 control and enrich its result."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.qat_phase_b7.b7_common import validate_control_source


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--control-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args, runner_args = parser.parse_known_args()
    if "--output" in runner_args or "--control-manifest" in runner_args:
        parser.error("wrapper owns --output and --control-manifest")
    manifest_path = args.control_manifest if args.control_manifest.is_absolute() else ROOT / args.control_manifest
    output = args.output if args.output.is_absolute() else ROOT / args.output
    try:
        verified = validate_control_source(manifest_path)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(f"control source validation failed: {exc}")
    def option_value(name: str):
        if name not in runner_args:
            return None
        index = runner_args.index(name)
        if index + 1 >= len(runner_args):
            parser.error(f"{name} requires a value")
        return runner_args[index + 1]
    samples_arg = option_value("--samples")
    candidate_arg = option_value("--candidate")
    if samples_arg is None or Path(samples_arg).resolve() != (ROOT / verified["archive"]).resolve():
        parser.error("runner --samples does not match cryptographically verified control archive")
    if candidate_arg != verified["archive_candidate"]:
        parser.error("runner --candidate does not match cryptographically verified archive candidate")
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
        **verified,
        "initial_anchor_hash": verified["verified_initial_anchor_hash"],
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
    payload.update({
        "recovery_candidate_generation_s": payload["candidate_generation_s"],
        "recovery_merge_s": payload["merge_s"],
        "recovery_scoring_s": payload["scoring_s"],
        "recovery_diagonalization_s": payload["diagonalization_s"],
        "recovery_coupling_evaluations": payload["proposal_evaluations"],
        "recovery_wall_time_s": payload.get("wall_time_s"),
    })
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
