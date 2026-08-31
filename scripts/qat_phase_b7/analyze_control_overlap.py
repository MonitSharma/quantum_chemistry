"""Compute C0 G128 anchor overlap diagnostics for a B7 control artifact."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from scripts.qat_phase_b7.b7_common import ANCHOR_SIZE, B6_K10_MANIFEST, determinants_from_manifest, overlap_metrics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("control", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.control.read_text(encoding="utf-8"))
    anchors = [Determinant(int(item["alpha"]), int(item["beta"])) for item in payload.get("determinants", [])]
    g128 = determinants_from_manifest(B6_K10_MANIFEST)[:ANCHOR_SIZE]
    if len(anchors) != ANCHOR_SIZE:
        raise SystemExit("REFUSED: control does not contain exactly 500 anchors")
    result = {"control": payload.get("control"), "initial_anchor_hash": ordered_determinant_hash(anchors), "g128_anchor_hash": ordered_determinant_hash(g128), "overlap_against_c0_g128": overlap_metrics(anchors, g128, get_hf_determinant(15, 15))}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
