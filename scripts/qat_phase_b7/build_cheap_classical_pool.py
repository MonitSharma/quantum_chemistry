"""Prepare a bounded union of inexpensive classical proposal families.

This is preparation infrastructure only. It does not execute recovery and does
not make a claim about the G128-only support difference.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.qat_phase_b7.b7_common import canonical_sha256
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from scripts.qat_phase_b7.b7_common import excitation_key


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--c3-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--top-per-family", type=int, default=500)
    args = parser.parse_args()
    if args.top_per_family <= 0:
        parser.error("top-per-family must be positive")
    source = json.loads(args.c3_manifest.read_text(encoding="utf-8"))
    proposals = source.get("proposal_candidates") or []
    if not proposals:
        parser.error("C3 manifest has no proposal candidates")
    strong_coupling = sorted(proposals, key=lambda item: (-abs(item["coupling"]), item["determinant"]["alpha"], item["determinant"]["beta"]))[: args.top_per_family]
    perturbative = proposals[: args.top_per_family]
    hf = get_hf_determinant(15, 15)
    low_order = [
        item for item in proposals
        if excitation_key(Determinant(int(item["determinant"]["alpha"]), int(item["determinant"]["beta"])), hf)[0] <= 2
    ][: args.top_per_family]
    families = {"strong_hamiltonian_coupling": strong_coupling, "perturbative_importance": perturbative, "low_cost_connected_pool": low_order}
    union = {}
    for family, items in families.items():
        for item in items:
            key = (item["determinant"]["alpha"], item["determinant"]["beta"])
            union.setdefault(key, {"determinant": item["determinant"], "families": []})["families"].append(family)
    payload = {
        "schema_version": 1, "status": "B7_C_CHEAP_PREPARED", "control": "C_CHEAP", "source": "C3_HAMILTONIAN_PERTURBATIVE",
        "policy": "union only; no execution or post-hoc selection; low_cost_connected_pool means excitation rank <= 2 relative to HF; future S_G128\\S_C_cheap analysis must use this frozen source",
        "top_per_family": args.top_per_family, "family_counts": {name: len(items) for name, items in families.items()}, "union_count": len(union),
        "source_proposal_hash": source["source_proposal_hash"], "union_hash": canonical_sha256(list(union.values())), "determinants": list(union.values()),
        "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
